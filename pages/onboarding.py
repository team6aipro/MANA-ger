"""Questionnaire de bienvenue : les RÈGLES STRICTES (allergies, cacherout, budget, temps). Pas de goûts ici."""

import streamlit as st

from components import theme
from core import contexte as cx
from core import db, donnees
from services import regles

theme.etroite()
u = cx.utilisateur()
prefs = cx.preferences()
catalogue = donnees.catalogue()

EMOJI_ALLERGENES = {
    "gluten": "🌾", "lait": "🥛", "oeufs": "🥚", "arachides": "🥜", "fruits_a_coque": "🌰", "sesame": "⚪",
    "soja": "🫘", "poisson": "🐟", "crustaces": "🦐", "mollusques": "🐚", "moutarde": "🟡", "celeri": "🥬",
    "lupin": "🌼", "sulfites": "🍷",
}  # fmt: skip
ETAPES = [
    ("🚨", "Des allergies ?", "Ces plats ne vous seront JAMAIS proposés. Touchez ce qui s'applique, ou passez."),
    ("🙅", "Des ingrédients que vous n'aimez pas ?", "Facultatif : on les évitera dans vos menus."),
    ("🍽️", "Qu'est-ce que vous mangez ?", "Un plat ne mélange jamais viande et lait : c'est vérifié par le code."),
    ("💰", "Votre budget et votre table", "Pour la semaine, en shekels, et le nombre de personnes."),
    ("⏱", "Combien de temps pour cuisiner ?", "En semaine, le soir. On choisira des plats dans ce temps."),
]
PERSONNES = {1: "🧍 Seul", 2: "👥 2", 3: "👥 3", 4: "👥 4"}
TYPES = {"parve": "🥕 Parvé", "halavi": "🧀 Halavi (lait)", "bassari": "🍗 Bassari (viande)"}
REGIMES = {"vegetarien": "🌱 Végétarien", "sans_gluten": "🌾 Sans gluten"}
TEMPS = {20: "⚡ 20 min", 30: "30 min", 45: "45 min", 60: "1 h", 90: "Pas de limite"}

etat = st.session_state.setdefault(
    "onboarding",
    {
        "etape": 0,
        "allergenes": list(prefs.get("allergenes", [])),
        "a_eviter": list(prefs.get("a_eviter", [])),
        "cacherout": list(prefs["cacherout"]),
        "regimes": [r for r in REGIMES if prefs.get(r)],
        "budget": int(prefs["budget"]),
        "nb": prefs["nb_personnes"],
        "temps": prefs.get("temps_max") or 60,
    },
)
i = etat["etape"]

emoji, titre, aide = ETAPES[i]
points = "".join(f'<li class="{"fait" if k < i else ("actuel" if k == i else "")}"></li>' for k in range(len(ETAPES)))
st.markdown(
    f'<ol class="points-etapes" aria-label="Étape {i + 1} sur {len(ETAPES)}">{points}</ol>'
    f'<div class="question"><div class="grand" aria-hidden="true">{emoji}</div><h2>{titre}</h2><p>{aide}</p></div>',
    unsafe_allow_html=True,
)

with st.container(key="grandes-tuiles"):
    if i == 0:
        etat["allergenes"] = st.pills(
            "Allergies",
            list(regles.ALLERGENES),
            selection_mode="multi",
            format_func=lambda k: f"{EMOJI_ALLERGENES.get(k, '')} {regles.ALLERGENES[k]}",
            default=etat["allergenes"],
            label_visibility="collapsed",
        )
    elif i == 1:
        noms = {k: v["nom_fr"] for k, v in catalogue.items()}
        etat["a_eviter"] = st.multiselect(
            "Ingrédients que vous n'aimez pas",
            list(noms),
            default=etat["a_eviter"],
            format_func=noms.get,
            placeholder="Chercher un ingrédient (poisson, champignons…)",
            label_visibility="collapsed",
        )
    elif i == 2:
        etat["cacherout"] = st.pills(
            "Types de plats",
            list(TYPES),
            selection_mode="multi",
            format_func=TYPES.get,
            default=etat["cacherout"],
            label_visibility="collapsed",
        )
        etat["regimes"] = st.pills(
            "Régime",
            list(REGIMES),
            selection_mode="multi",
            format_func=REGIMES.get,
            default=etat["regimes"],
            label_visibility="collapsed",
        )
    elif i == 3:
        etat["budget"] = st.slider("Budget de la semaine (₪)", 50, 1000, etat["budget"], step=10, format="%d\u00a0₪")
        etat["nb"] = st.segmented_control(
            "Personnes", list(PERSONNES), format_func=PERSONNES.get, default=etat["nb"], label_visibility="collapsed"
        )
    else:
        etat["temps"] = st.segmented_control(
            "Temps", list(TEMPS), format_func=TEMPS.get, default=etat["temps"], label_visibility="collapsed"
        )


def enregistrer() -> None:
    db.ecrire_preferences(
        u["id"],
        {
            **prefs,
            "allergenes": etat["allergenes"] or [],
            "a_eviter": etat["a_eviter"],
            "cacherout": etat["cacherout"] or list(TYPES),
            "vegetarien": "vegetarien" in (etat["regimes"] or []),
            "sans_gluten": "sans_gluten" in (etat["regimes"] or []),
            "budget": float(etat["budget"]),
            "nb_personnes": etat["nb"] or 1,
            "temps_max": None if etat["temps"] == 90 else etat["temps"],
            "onboarding_fait": True,
        },
    )


def suivant() -> None:
    etat["etape"] += 1


def precedent() -> None:
    etat["etape"] -= 1


def terminer() -> None:
    enregistrer()
    st.session_state.pop("onboarding", None)
    st.session_state["vers_decouvrir"] = True


with st.container(horizontal=True, key="boutons_onboarding"):
    if i > 0:
        st.button("Précédent", on_click=precedent, icon=":material/arrow_back:")
    if i < len(ETAPES) - 1:
        st.button("Suivant", on_click=suivant, type="primary", icon=":material/arrow_forward:")
    else:
        st.button("Terminer", on_click=terminer, type="primary", icon=":material/check:")

if st.session_state.pop("vers_decouvrir", False):
    st.switch_page("pages/decouvrir.py")
