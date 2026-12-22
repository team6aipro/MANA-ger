"""Toutes les recettes : recherche, filtres et fiches. Les desserts et accompagnements ne sont visibles qu'ici."""

import streamlit as st

from components import badges, carte_recette, fiche, theme
from core import contexte as cx
from core import donnees
from services import images, menu, regles

PAR_PAGE = 24
GENRES = {"tout": "Tout", "diner": "🍽️ Dîners", "dessert": "🍰 Desserts", "accompagnement": "🥖 Pains et à-côtés"}
BADGES = {"diner": "Dîner", "dessert": "Dessert", "accompagnement": "À-côté"}
FILTRES = {
    "parve": "Parvé",
    "halavi": "Halavi (lait)",
    "bassari": "Bassari (viande)",
    "vege": "🌱 Végétarien",
    "sans_gluten": "🌾 Sans gluten",
    "rapide": "⚡ 30 min ou moins",
}

prefs = cx.preferences()
catalogue = donnees.catalogue()
recettes = cx.recettes()
prix_chaines = donnees.prix()["chaines"]
semaine, plats = cx.menu_courant()
dans_menu = {p["recette_id"] for p in plats or []}

theme.entete("Toutes les recettes", f"{len(recettes)} recettes à explorer, du dîner au dessert.")

recherche = st.text_input(
    "Rechercher un plat ou un ingrédient", placeholder="ex. poulet, chocolat, lentilles…", icon=":material/search:"
)
genre = (
    st.segmented_control("Type", list(GENRES), format_func=GENRES.get, default="tout", label_visibility="collapsed")
    or "tout"
)
filtres = st.pills(
    "Filtres", list(FILTRES), selection_mode="multi", format_func=FILTRES.get, label_visibility="collapsed"
)
profil_seul = st.toggle("Seulement ce qui respecte mon profil (allergies, cacherout, régime)", value=True)

mots = recherche.lower().split()
cacherouts = [f for f in filtres if f in ("parve", "halavi", "bassari")]
liste = []
for r in recettes.values():
    if genre != "tout" and menu.genre(r) != genre:
        continue
    if profil_seul and not regles.compatible(r, prefs, catalogue):
        continue
    if mots:
        texte = " ".join([r["nom"], *(catalogue[i["id"]]["nom_fr"] for i in r["ingredients"])]).lower()
        if not all(m in texte for m in mots):
            continue
    props = regles.proprietes(r, catalogue)
    if cacherouts and props["cacherout"] not in cacherouts:
        continue
    if ("vege" in filtres and not props["vegetarien"]) or ("sans_gluten" in filtres and not props["sans_gluten"]):
        continue
    if "rapide" in filtres and (r.get("minutes") or 999) > 30:
        continue
    liste.append((r, props))
liste.sort(key=lambda x: (images.chemin_photo(x[0]["id"]) is None, x[0]["nom"]))  # les plats en photo d'abord

# Changer un filtre ramène à la première page.
cle = (recherche, genre, tuple(filtres), profil_seul)
if st.session_state.get("recettes_filtre") != cle:
    st.session_state["recettes_filtre"] = cle
    st.session_state["recettes_nb"] = PAR_PAGE
nb = st.session_state["recettes_nb"]

if not liste:
    theme.etat_vide("🔎", "Aucune recette trouvée", "Essayez un autre mot ou retirez un filtre.")
    st.stop()

pluriel = "s" if len(liste) > 1 else ""
st.markdown(f'<p role="status"><b>{len(liste)}</b> recette{pluriel}</p>', unsafe_allow_html=True)
st.markdown(badges.legende(), unsafe_allow_html=True)

with st.container(key="grille"):
    for r, props in liste[:nb]:
        with st.container(key=f"jour_r_{r['id']}"):
            cout = cx.cout_portion_txt(r, catalogue, prix_chaines)
            st.markdown(
                carte_recette.carte_jour(BADGES[menu.genre(r)], r, props, catalogue, cout=cout), unsafe_allow_html=True
            )
            if not profil_seul and not regles.compatible(r, prefs, catalogue):
                st.warning("Ne respecte pas votre profil.")
            if st.button(f"Ouvrir la recette : {r['nom']}", key=f"ouvrir_{r['id']}"):
                fiche.ouvrir(r, prefs["nb_personnes"], catalogue, cout, semaine, r["id"] in dans_menu)

if nb < len(liste):

    def voir_plus() -> None:
        st.session_state["recettes_nb"] += PAR_PAGE

    st.button(
        f"Voir plus de recettes ({len(liste) - nb} restantes)",
        on_click=voir_plus,
        icon=":material/expand_more:",
        width="stretch",
    )
