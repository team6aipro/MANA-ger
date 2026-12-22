"""Configuration centralisée : chemins, constantes et secrets.

Les secrets (clés d'API) ne sont JAMAIS écrits dans le code : ils viennent, dans cet ordre,
des variables d'environnement, du fichier `.env` (ignoré par git) ou de `st.secrets`.
"""

import os
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_DATA = RACINE / "data"
DOSSIER_PHOTOS = DOSSIER_DATA / "photos"
DOSSIER_STYLES = RACINE / "styles"

# Les 3 chaînes comparées. Clé interne -> nom affiché.
CHAINES = {"shufersal": "Shufersal", "rami_levy": "Rami Levy", "osher_ad": "Osher Ad"}

# Recommandation : nombre de cartes du swipe et part d'exploration dans le menu.
NB_CARTES_SWIPE = 20
PART_EXPLORATION = 0.12


def chemin_db() -> Path:
    """Fichier SQLite (relu à chaque appel : les tests le changent avec PANIER_DB)."""
    return Path(os.environ.get("PANIER_DB", RACINE / "panier.db"))


def _lire_env_fichier() -> dict[str, str]:
    """Lit `.env` (lignes CLE=valeur, `#` pour les commentaires)."""
    fichier = RACINE / ".env"
    valeurs: dict[str, str] = {}
    if fichier.exists():
        for ligne in fichier.read_text(encoding="utf-8").splitlines():
            ligne = ligne.strip()
            if ligne and not ligne.startswith("#") and "=" in ligne:
                cle, _, valeur = ligne.partition("=")
                valeurs[cle.strip()] = valeur.strip().strip("\"'")
    return valeurs


def secret(nom: str, defaut: str | None = None) -> str | None:
    """Renvoie un secret (clé d'API…) ou `defaut` s'il n'est pas configuré."""
    if os.environ.get(nom):
        return os.environ[nom]
    if valeur := _lire_env_fichier().get(nom):
        return valeur
    try:
        import streamlit as st

        if nom in st.secrets:
            return str(st.secrets[nom])
    except Exception:  # pas de fichier secrets.toml
        pass
    return defaut
