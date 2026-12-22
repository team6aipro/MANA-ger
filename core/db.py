"""Base de données SQLite : utilisateurs, préférences, menus, recettes créées par l'IA.

Le fichier panier.db est créé automatiquement (et ignoré par git).
"""

import json
import sqlite3
from datetime import date, datetime, timedelta

from . import config

PREFS_DEFAUT = {
    "budget": 200.0,
    "nb_personnes": 1,
    "cacherout": ["parve", "halavi", "bassari"],
    "vegetarien": False,
    "sans_gluten": False,
    "a_eviter": [],  # ids d'ingrédients détestés (règle stricte)
    "allergenes": [],  # allergènes déclarés (règle stricte, jamais d'exception)
    "temps_max": 60,  # minutes de cuisine maximum en semaine
    "onboarding_fait": False,
    "afficher_hebreu": True,  # noms hébreux des produits (liste de courses, etc.)
    "prenom": "",
    "magasins": {},  # {chaine: id du magasin préféré}
}

# --- Migrations -------------------------------------------------------------------------
# Chaque migration est appliquée UNE fois, dans l'ordre, et ne supprime jamais de données.
# Pour modifier la base : ajouter une entrée à la fin (ne jamais changer une ancienne).
MIGRATIONS: list[tuple[int, str]] = [
    (
        1,
        """
CREATE TABLE IF NOT EXISTS utilisateurs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    nom TEXT,
    cree_le TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS preferences (
    utilisateur_id INTEGER PRIMARY KEY REFERENCES utilisateurs(id),
    donnees TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS menus (
    utilisateur_id INTEGER NOT NULL REFERENCES utilisateurs(id),
    semaine TEXT NOT NULL,          -- date du dimanche qui commence la semaine
    plats TEXT NOT NULL,            -- JSON : liste de 7 plats
    maj_le TEXT NOT NULL,
    PRIMARY KEY (utilisateur_id, semaine)
);
CREATE TABLE IF NOT EXISTS recettes_ia (
    id TEXT PRIMARY KEY,
    utilisateur_id INTEGER NOT NULL REFERENCES utilisateurs(id),
    donnees TEXT NOT NULL,
    cree_le TEXT NOT NULL
);
""",
    ),
    (
        2,
        """
CREATE TABLE IF NOT EXISTS interactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    utilisateur_id INTEGER NOT NULL REFERENCES utilisateurs(id),
    recette_id TEXT NOT NULL,
    action TEXT NOT NULL,           -- like, dislike, superlike, cuisine, change, retire, ouverte
    cree_le TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_interactions_user ON interactions (utilisateur_id, cree_le);
""",
    ),
    (
        3,
        """
CREATE TABLE IF NOT EXISTS photos (
    recette_id TEXT PRIMARY KEY,
    fichier TEXT NOT NULL,          -- nom du fichier dans data/photos/
    auteur TEXT NOT NULL,
    licence TEXT NOT NULL,
    page TEXT,                      -- page de la photo (crédit cliquable)
    source TEXT NOT NULL,           -- wikimedia, unsplash, pexels, local
    mis_a_jour_le TEXT NOT NULL
);
""",
    ),
    (
        4,
        """
CREATE TABLE IF NOT EXISTS supplements_courses (
    utilisateur_id INTEGER NOT NULL REFERENCES utilisateurs(id),
    semaine TEXT NOT NULL,
    recette_id TEXT NOT NULL,
    portions INTEGER NOT NULL,
    PRIMARY KEY (utilisateur_id, semaine, recette_id)
);
""",
    ),
]

_migrees: set[str] = set()


def migrer(con: sqlite3.Connection) -> int:
    """Applique les migrations manquantes. Renvoie la version finale du schéma."""
    con.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY, appliquee_le TEXT NOT NULL)")
    faites = {r[0] for r in con.execute("SELECT version FROM schema_version")}
    for version, sql in MIGRATIONS:
        if version not in faites:
            con.executescript(sql)
            con.execute(
                "INSERT INTO schema_version (version, appliquee_le) VALUES (?, ?)",
                (version, datetime.now().isoformat(timespec="seconds")),
            )
    con.commit()
    return max(v for v, _ in MIGRATIONS)


def connexion() -> sqlite3.Connection:
    chemin = config.chemin_db()
    con = sqlite3.connect(chemin)
    con.row_factory = sqlite3.Row
    if str(chemin) not in _migrees:
        migrer(con)
        _migrees.add(str(chemin))
    return con


def _maintenant() -> str:
    return datetime.now().isoformat(timespec="seconds")


def debut_semaine(jour: date | None = None) -> str:
    """En Israël la semaine commence le dimanche."""
    jour = jour or date.today()
    return (jour - timedelta(days=(jour.weekday() + 1) % 7)).isoformat()


def utilisateur(email: str, nom: str | None = None) -> int:
    """Renvoie l'id de l'utilisateur, en le créant si besoin."""
    email = email.strip().lower()
    with connexion() as con:
        ligne = con.execute("SELECT id FROM utilisateurs WHERE email = ?", (email,)).fetchone()
        if ligne:
            return ligne["id"]
        cur = con.execute(
            "INSERT INTO utilisateurs (email, nom, cree_le) VALUES (?, ?, ?)", (email, nom, _maintenant())
        )
        return cur.lastrowid


def lire_preferences(uid: int) -> dict | None:
    with connexion() as con:
        ligne = con.execute("SELECT donnees FROM preferences WHERE utilisateur_id = ?", (uid,)).fetchone()
    if ligne is None:
        return None
    stockees = json.loads(ligne["donnees"])
    # Profils créés avant l'onboarding : on ne les force pas à le refaire (le swipe reste
    # proposé dans le Profil).
    stockees.setdefault("onboarding_fait", True)
    return {**PREFS_DEFAUT, **stockees}


def ecrire_preferences(uid: int, prefs: dict) -> None:
    with connexion() as con:
        con.execute(
            "INSERT INTO preferences (utilisateur_id, donnees) VALUES (?, ?) "
            "ON CONFLICT(utilisateur_id) DO UPDATE SET donnees = excluded.donnees",
            (uid, json.dumps(prefs, ensure_ascii=False)),
        )


def lire_menu(uid: int, semaine: str) -> list[dict] | None:
    with connexion() as con:
        ligne = con.execute(
            "SELECT plats FROM menus WHERE utilisateur_id = ? AND semaine = ?", (uid, semaine)
        ).fetchone()
    return None if ligne is None else json.loads(ligne["plats"])


def dernier_menu(uid: int) -> tuple[str, list[dict]] | None:
    with connexion() as con:
        ligne = con.execute(
            "SELECT semaine, plats FROM menus WHERE utilisateur_id = ? " "ORDER BY semaine DESC LIMIT 1", (uid,)
        ).fetchone()
    return None if ligne is None else (ligne["semaine"], json.loads(ligne["plats"]))


def ecrire_menu(uid: int, semaine: str, plats: list[dict]) -> None:
    with connexion() as con:
        con.execute(
            "INSERT INTO menus (utilisateur_id, semaine, plats, maj_le) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(utilisateur_id, semaine) DO UPDATE SET plats = excluded.plats, "
            "maj_le = excluded.maj_le",
            (uid, semaine, json.dumps(plats, ensure_ascii=False), _maintenant()),
        )


def ajouter_recette_ia(uid: int, recette: dict) -> None:
    with connexion() as con:
        con.execute(
            "INSERT OR REPLACE INTO recettes_ia (id, utilisateur_id, donnees, cree_le) " "VALUES (?, ?, ?, ?)",
            (recette["id"], uid, json.dumps(recette, ensure_ascii=False), _maintenant()),
        )


def recettes_ia(uid: int) -> list[dict]:
    with connexion() as con:
        lignes = con.execute(
            "SELECT donnees FROM recettes_ia WHERE utilisateur_id = ? ORDER BY cree_le", (uid,)
        ).fetchall()
    return [json.loads(ligne["donnees"]) for ligne in lignes]


# --- Interactions (alimentent le profil de goûts) ----------------------------------------
ACTIONS = ("like", "dislike", "superlike", "cuisine", "change", "retire", "ouverte")


def enregistrer_interaction(uid: int, recette_id: str, action: str) -> None:
    if action not in ACTIONS:
        raise ValueError(f"action inconnue : {action}")
    with connexion() as con:
        con.execute(
            "INSERT INTO interactions (utilisateur_id, recette_id, action, cree_le) VALUES (?, ?, ?, ?)",
            (uid, recette_id, action, _maintenant()),
        )


def interactions(uid: int) -> list[dict]:
    """Toutes les interactions de l'utilisateur, de la plus ancienne à la plus récente."""
    with connexion() as con:
        lignes = con.execute(
            "SELECT recette_id, action, cree_le FROM interactions " "WHERE utilisateur_id = ? ORDER BY id", (uid,)
        ).fetchall()
    return [dict(ligne) for ligne in lignes]


def annuler_derniere_interaction(uid: int, recette_id: str) -> None:
    """Annule le dernier choix de swipe sur une recette (bouton « Annuler »)."""
    with connexion() as con:
        con.execute(
            "DELETE FROM interactions WHERE id = (SELECT MAX(id) FROM interactions "
            "WHERE utilisateur_id = ? AND recette_id = ? AND action IN ('like','dislike','superlike'))",
            (uid, recette_id),
        )


def reinitialiser_gouts(uid: int) -> None:
    with connexion() as con:
        con.execute("DELETE FROM interactions WHERE utilisateur_id = ?", (uid,))


# --- Photos (crédits enregistrés une seule fois) -----------------------------------------
def lire_photo(recette_id: str) -> dict | None:
    with connexion() as con:
        ligne = con.execute("SELECT * FROM photos WHERE recette_id = ?", (recette_id,)).fetchone()
    return None if ligne is None else dict(ligne)


def toutes_photos() -> dict[str, dict]:
    with connexion() as con:
        return {r["recette_id"]: dict(r) for r in con.execute("SELECT * FROM photos")}


def ecrire_photo(recette_id: str, fichier: str, auteur: str, licence: str, page: str, source: str) -> None:
    with connexion() as con:
        con.execute(
            "INSERT INTO photos (recette_id, fichier, auteur, licence, page, source, mis_a_jour_le) "
            "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(recette_id) DO UPDATE SET fichier=excluded.fichier, "
            "auteur=excluded.auteur, licence=excluded.licence, page=excluded.page, source=excluded.source, "
            "mis_a_jour_le=excluded.mis_a_jour_le",
            (recette_id, fichier, auteur, licence, page, source, _maintenant()),
        )


# --- Recettes ajoutées à la liste de courses sans être dans le menu ----------------------
def ajouter_supplement(uid: int, semaine: str, recette_id: str, portions: int) -> None:
    with connexion() as con:
        con.execute(
            "INSERT INTO supplements_courses (utilisateur_id, semaine, recette_id, portions) "
            "VALUES (?, ?, ?, ?) ON CONFLICT(utilisateur_id, semaine, recette_id) "
            "DO UPDATE SET portions = excluded.portions",
            (uid, semaine, recette_id, portions),
        )


def supplements(uid: int, semaine: str) -> list[dict]:
    with connexion() as con:
        lignes = con.execute(
            "SELECT recette_id, portions FROM supplements_courses " "WHERE utilisateur_id = ? AND semaine = ?",
            (uid, semaine),
        ).fetchall()
    return [dict(ligne) for ligne in lignes]


def retirer_supplement(uid: int, semaine: str, recette_id: str) -> None:
    with connexion() as con:
        con.execute(
            "DELETE FROM supplements_courses WHERE utilisateur_id = ? AND semaine = ? AND recette_id = ?",
            (uid, semaine, recette_id),
        )
