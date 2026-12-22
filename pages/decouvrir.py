"""Tinder de recettes : on swipe des plats pour apprendre vos goûts. Les règles strictes passent avant tout."""

import html

import streamlit as st

from components import theme
from components.badges import DEFINITIONS, NOMS_CACHEROUT
from components.swipe import carte_swipe
from core import config, db, donnees
from core import contexte as cx
from services import images, menu, regles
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
    aimes = "".join(f'<span class="chip ok">{html.escape(n)}</span>' for n in resume["aimes"])
    moins = f"<p>Vous aimez moins : {html.escape(', '.join(resume['evites']))}.</p>" if resume["evites"] else ""
    st.markdown(
        '<div class="fin-swipe"><div class="grand" aria-hidden="true">🎉</div>'
        "<h2>On a appris que vous aimez…</h2>"
        + (f'<div class="chips">{aimes}</div>' if aimes else "<p>Continuez : on ne vous connaît pas encore assez.</p>")
        + moins
        + "<p>Vos prochains menus en tiendront compte, et vous pouvez tout modifier dans votre profil.</p></div>",
        unsafe_allow_html=True,
    )
    with st.container(horizontal=True, key="actions_fin"):
        st.page_link("pages/menu_semaine.py", label="Voir mon menu", icon=":material/restaurant:")
        st.button("Continuer à découvrir", on_click=recommencer, icon=":material/refresh:")
    st.stop()

recette = recettes[rid]
props = regles.proprietes(recette, catalogue)
principaux = [catalogue[i["id"]]["nom_fr"] for i in recette["ingredients"] if catalogue[i["id"]].get("principal")]
chips_plat = [
    {
        "cle": props["cacherout"],
        "texte": NOMS_CACHEROUT[props["cacherout"]],
        "aide": DEFINITIONS.get(props["cacherout"]),
    }
]
if props["vegetarien"]:
    chips_plat.append({"cle": "", "texte": "🌱 Végétarien"})
if props["sans_gluten"]:
    chips_plat.append({"cle": "", "texte": "Sans gluten"})

choix = carte_swipe(
    {
        "id": rid,
        "nom": recette["nom"],
        "cacherout": props["cacherout"],
        "chips": chips_plat,
        "minutes": recette.get("minutes"),
        "cout": cx.cout_portion_txt(recette, catalogue, prix_chaines),
        "ingredients": ", ".join(principaux),
        "photo": images.data_uri(rid, images.LARGEUR_CARTE),
        "emoji": recette.get("emoji", "🍽️"),
        "peut_annuler": bool(pile["historique"]),
        "position": f"Recette {fait + 1} sur {total}.",
    },
    cle=f"swipe_{rid}_{fait}",
)
if choix and choix.get("id") == rid:
    if choix["action"] == "annuler":
        annuler()
    elif choix["action"] == "passer":
        choisir(None)
    elif choix["action"] in ("like", "dislike", "superlike"):
        choisir(choix["action"])
    st.rerun()
