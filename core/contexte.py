"""Fonctions partagées par toutes les pages Streamlit."""

import streamlit as st

from services import formats, menu

from . import db, donnees


def utilisateur() -> dict:
    return st.session_state["utilisateur"]


def preferences() -> dict:
    return db.lire_preferences(utilisateur()["id"]) or dict(db.PREFS_DEFAUT)


def recettes() -> dict:
    """Recettes de base + recettes IA de l'utilisateur, par id."""
    tout = {r["id"]: r for r in donnees.recettes_base()}
    tout.update({r["id"]: r for r in db.recettes_ia(utilisateur()["id"])})
    return tout


def menu_courant() -> tuple[str, list[dict] | None]:
    """(semaine, plats) : le menu le plus récent de l'utilisateur."""
    dernier = db.dernier_menu(utilisateur()["id"])
    return dernier if dernier else (db.debut_semaine(), None)


def sauver_menu(semaine: str, plats: list[dict]) -> None:
    db.ecrire_menu(utilisateur()["id"], semaine, plats)


def bandeau_prix_fictifs() -> None:
    """Bandeau d'information sur les prix : UNE seule ligne, affichée une fois pour toutes les pages (app.py).

    Prix fictifs : le bandeau peut être masqué pour la session, une pastille « Prix fictifs » reste dans le pied de page.
    """
    p = donnees.prix()
    if not p["fictif"]:
        st.caption(
            f"Prix publiés par les chaînes, mis à jour le {formats.date_longue(p['date'])}. "
            "Promotions réservées aux membres de club non appliquées."
        )
        return
    if st.session_state.get("bandeau_masque"):
        return
    with st.container(horizontal=True, vertical_alignment="center", key="bandeau_prix", gap="small"):
        st.markdown(
            '<p class="bandeau-texte"><b>⚠️ Prix fictifs</b> · données d\'essai, pas les vrais prix des magasins.</p>',
            unsafe_allow_html=True,
        )
        if st.button(
            "Masquer", icon=":material/close:", type="tertiary", key="masquer_bandeau", help="Masquer ce message"
        ):
            st.session_state["bandeau_masque"] = True
            st.rerun()


def shekels(x: float) -> str:
    """Prix au format français : « 138,04 ₪ » (voir services/formats.py)."""
    return formats.prix(x)


def lien_jour(i: int) -> str:
    return menu.JOURS[i]


def cout_portion_txt(recette: dict, catalogue: dict, prix_chaines: dict) -> str:
    """Coût d'UNE portion dans la chaîne la moins chère : « ≈ 6,18 ₪ »."""
    c = menu.cout_plat(recette, catalogue, prix_chaines, 1)
    return "?" if c is None else f"≈{formats.NBSP}{formats.prix(c)}"


def noter(recette_id: str | None, action: str) -> None:
    """Enregistre une interaction (like, retire, cuisine…) : elle alimente le profil de goûts."""
    if recette_id:
        db.enregistrer_interaction(utilisateur()["id"], recette_id, action)
