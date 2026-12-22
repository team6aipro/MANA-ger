"""Tinder de recettes : on swipe des plats pour apprendre vos goûts. Les règles strictes passent avant tout."""

import html

import streamlit as st

from components import carte_recette, theme
from core import config, db, donnees
from core import contexte as cx
from services import menu, regles
from services import preferences as gouts

theme.etroite()
u = cx.utilisateur()
if db.lire_preferences(u["id"]) is None:
    st.switch_page("pages/onboarding.py")

prefs = cx.preferences()
catalogue = donnees.catalogue()
recettes = cx.recettes()
prix_chaines = donnees.prix()["chaines"]
ids = menu.candidats(recettes, prefs, catalogue)  # RÈGLES STRICTES : seules ces recettes peuvent apparaître

pile = st.session_state.setdefault("swipe", {"vues": [], "historique": []})


def choisir(action: str | None) -> None:
    """Enregistre le choix sur la carte courante (None = passer : rien n'est appris)."""
    rid = st.session_state["swipe_courante"]
    if action:
        cx.noter(rid, action)
    pile["vues"].append(rid)
    pile["historique"].append((rid, action))
    st.session_state.pop("swipe_courante", None)


def annuler() -> None:
    if not pile["historique"]:
        return
    rid, action = pile["historique"].pop()
    pile["vues"].remove(rid)
    if action:
        db.annuler_derniere_interaction(u["id"], rid)
    st.session_state["swipe_courante"] = rid


def recommencer() -> None:
    st.session_state.pop("swipe", None)
    st.session_state.pop("swipe_courante", None)


theme.entete("Découvrir des recettes", "Dites-nous ce qui vous donne envie : on apprend vos goûts.")

if not ids:
    theme.etat_vide(
        "🤔", "Aucune recette ne correspond", "Vos règles (allergies, régime…) excluent tout. Assouplissez-les."
    )
    st.page_link("pages/preferences.py", label="Modifier mon profil", icon=":material/tune:")
    st.stop()

total = min(config.NB_CARTES_SWIPE, len(ids))
fait = len(pile["vues"])

if "swipe_courante" not in st.session_state and fait < total:
    suivante = gouts.cartes_a_swiper(ids, recettes, catalogue, set(pile["vues"]), db.interactions(u["id"]))
    if suivante:
        st.session_state["swipe_courante"] = suivante

st.progress(min(fait / total, 1.0), text=f"{fait} / {total} recettes vues")

rid = st.session_state.get("swipe_courante")
if rid is None:
    # --- Fin : ce qu'on a appris ---
    resume = gouts.resume_gouts(gouts.profil(db.interactions(u["id"]), recettes, catalogue), catalogue)
    st.markdown('<h2 class="titre-section">On a appris que vous aimez…</h2>', unsafe_allow_html=True)
    if resume["aimes"]:
        st.markdown(
            "".join(f'<span class="chip ok">{html.escape(n)}</span> ' for n in resume["aimes"]), unsafe_allow_html=True
        )
    else:
        st.write("Pas encore assez de choix : continuez pour qu'on vous connaisse mieux.")
    if resume["evites"]:
        st.caption("Moins : " + ", ".join(resume["evites"]))
    with st.container(horizontal=True):
        st.page_link("pages/menu_semaine.py", label="Voir mon menu", icon=":material/restaurant:")
        st.button("Continuer à découvrir", on_click=recommencer, icon=":material/refresh:")
    st.stop()

recette = recettes[rid]
props = regles.proprietes(recette, catalogue)
cout = cx.cout_portion_txt(recette, catalogue, prix_chaines)
principaux = [catalogue[i["id"]]["nom_fr"] for i in recette["ingredients"] if catalogue[i["id"]].get("principal")]
with st.container(key="jour_swipe"):
    st.markdown(
        carte_recette.carte_jour("À vous de choisir", recette, props, catalogue, cout=cout)
        + (f'<p class="ingredients-cle">{html.escape(", ".join(principaux))}</p>' if principaux else ""),
        unsafe_allow_html=True,
    )

with st.container(horizontal=True, key="actions_swipe", gap="small"):
    st.button("Pas pour moi", icon=":material/close:", on_click=choisir, args=("dislike",), shortcut="ArrowLeft")
    st.button(
        "J'aime", icon=":material/favorite:", on_click=choisir, args=("like",), shortcut="ArrowRight", type="primary"
    )
    st.button("J'adore", icon=":material/star:", on_click=choisir, args=("superlike",), shortcut="ArrowUp")
with st.container(horizontal=True, key="actions_swipe_2", gap="small"):
    st.button(
        "Annuler", icon=":material/undo:", on_click=annuler, disabled=not pile["historique"], shortcut="Backspace"
    )
    st.button("Passer", icon=":material/skip_next:", on_click=choisir, args=(None,), shortcut="ArrowDown")
st.caption("Clavier : ← pas pour moi · → j'aime · ↑ j'adore · ↓ passer · Retour arrière : annuler")
