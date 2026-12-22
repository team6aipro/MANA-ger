"""Fiche recette : bannière photo, portions ajustables, ingrédients cochables, étapes numérotées."""

import html

import streamlit as st

from core import contexte as cx
from core import db
from services import regles

from . import badges, carte_recette, theme


def quantite_lisible(q: float, unite: str) -> str:
    """240 -> « 240 g », 1500 -> « 1,5 kg », 0.5 pièce -> « ½ »."""
    if unite == "piece":
        entier, reste = int(q), q - int(q)
        frac = {0.25: "¼", 0.5: "½", 0.75: "¾"}.get(round(reste, 2), "")
        if not frac and reste:
            return f"{q:.1f}".replace(".", ",")
        return (f"{entier} " if entier else "") + frac if frac else str(entier)
    if q >= 1000:
        return f"{q / 1000:.2f}".rstrip("0").rstrip(".").replace(".", ",") + (" kg" if unite == "g" else " L")
    return f"{q:g} {unite}"


def afficher(recette: dict, nb_defaut: int, catalogue: dict, prix_txt: str, semaine: str = "", dans_menu: bool = False):
    props = regles.proprietes(recette, catalogue)
    st.markdown(
        f'<div class="hero t-{props["cacherout"]}">{carte_recette.visuel_grand(recette, catalogue)}</div>',
        unsafe_allow_html=True,
    )
    credit = carte_recette.credit_photo(recette["id"])
    if credit:
        st.markdown(credit, unsafe_allow_html=True)
    st.markdown(
        f'<h2 class="fiche-titre">{html.escape(recette["nom"])}</h2>'
        f'<p class="carte-sous">{html.escape(recette.get("description", ""))}</p>'
        + badges.chips(props, ia=recette.get("source") == "ia"),
        unsafe_allow_html=True,
    )
    if props["allergenes"]:
        noms = ", ".join(regles.ALLERGENES[a] for a in props["allergenes"])
        st.caption(f"Contient : {noms}.")

    prep, cuis = recette.get("preparation"), recette.get("cuisson")
    tuiles = []
    if prep is not None:
        tuiles.append(("🔪", "Préparation", f"{prep} min"))
    if cuis is not None:
        tuiles.append(("🔥", "Cuisson", "aucune" if cuis == 0 else f"{cuis} min"))
    if recette.get("minutes"):
        tuiles.append(("⏱", "Total", f"{recette['minutes']} min"))
    tuiles.append(("💰", "Par portion", prix_txt))
    st.markdown(
        '<div class="tuiles">'
        + "".join(f'<div><span aria-hidden="true">{e}</span><small>{t}</small><b>{v}</b></div>' for e, t, v in tuiles)
        + "</div>",
        unsafe_allow_html=True,
    )

    portions = st.number_input(
        "Nombre de portions", min_value=1, max_value=12, value=nb_defaut, step=1, key=f"portions_{recette['id']}"
    )
    st.markdown(f"### Ingrédients · {portions} portion{'s' if portions > 1 else ''}")
    st.caption("Cochez ce que vous avez déjà à la maison.")
    for ing in recette["ingredients"]:
        f = catalogue[ing["id"]]
        q = quantite_lisible(ing["quantite"] * portions, f["unite"])
        st.checkbox(f"{f['emoji']} {f['nom_fr']} · **{q}**", key=f"ing_{recette['id']}_{ing['id']}")
    st.caption("Sel, poivre et eau : supposés déjà à la maison.")

    if semaine:
        if dans_menu:
            st.caption("✔ Ce plat est dans votre menu : ses ingrédients sont déjà dans la liste de courses.")
        elif st.button("Ajouter aux courses", icon=":material/add_shopping_cart:", type="primary", width="stretch"):
            db.ajouter_supplement(cx.utilisateur()["id"], semaine, recette["id"], int(portions))
            st.toast(f"« {recette['nom']} » ajouté à la liste de courses", icon="🛒")

    st.markdown("### Préparation")
    st.caption("Cochez les étapes au fur et à mesure.")
    if recette.get("source") == "mealdb":
        st.info(
            "Étapes en anglais pour l'instant (source : TheMealDB). Temps estimés, quantités converties par personne.",
            icon=":material/translate:",
        )
    for n, etape in enumerate(recette["etapes"], 1):
        st.checkbox(f"**{n}.** {etape}", key=f"etape_{recette['id']}_{n}")

    if recette.get("astuce"):
        st.markdown(
            f'<div class="astuce">{theme.deco("💡 ")}<b>Astuce</b> · {html.escape(recette["astuce"])}</div>',
            unsafe_allow_html=True,
        )


@st.dialog("Recette", width="large")
def ouvrir(recette: dict, nb: int, catalogue: dict, prix_txt: str, semaine: str = "", dans_menu: bool = False) -> None:
    if not st.session_state.get(f"_vue_{recette['id']}"):  # une seule fois par session (le dialogue se réexécute)
        cx.noter(recette["id"], "ouverte")
        st.session_state[f"_vue_{recette['id']}"] = True
    afficher(recette, nb, catalogue, prix_txt, semaine, dans_menu)
