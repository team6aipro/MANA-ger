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

ETAPES = ["Allergies", "Alimentation", "Budget", "Temps"]
PERSONNES = {1: "🧍 Seul", 2: "👥 2", 3: "👥 3", 4: "👥 4"}
TYPES = {"parve": "🥕 Parvé", "halavi": "🧀 Halavi (lait)", "bassari": "🍗 Bassari (viande)"}
REGIMES = {"vegetarien": "🌱 Végétarien", "sans_gluten": "🌾 Sans gluten"}
TEMPS = {20: "20 min", 30: "30 min", 45: "45 min", 60: "1 h", 90: "Pas de limite"}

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

theme.entete("Bienvenue 👋", "4 questions rapides pour des menus faits pour vous.")
st.progress((i + 1) / len(ETAPES), text=f"Étape {i + 1} sur {len(ETAPES)} · {ETAPES[i]}")

with st.container(border=True):
    if i == 0:
        st.markdown("**🚨 Avez-vous des allergies ?**")
        etat["allergenes"] = st.pills(
            "Allergies",
            list(regles.ALLERGENES),
            selection_mode="multi",
            format_func=regles.ALLERGENES.get,
            default=etat["allergenes"],
            label_visibility="collapsed",
        )
        st.caption("Ces plats ne vous seront JAMAIS proposés. Sans réponse, aucune allergie n'est déclarée.")
        noms = {k: v["nom_fr"] for k, v in catalogue.items()}
        etat["a_eviter"] = st.multiselect(
            "Ingrédients que vous n'aimez pas (facultatif)",
            list(noms),
            default=etat["a_eviter"],
            format_func=noms.get,
            placeholder="Choisir des ingrédients",
        )
    elif i == 1:
        st.markdown("**🍽️ Que mangez-vous ?**")
        etat["cacherout"] = st.pills(
            "Types de plats",
            list(TYPES),
            selection_mode="multi",
            format_func=TYPES.get,
            default=etat["cacherout"],
            label_visibility="collapsed",
        )
        st.caption("Un plat ne mélange jamais viande et lait : c'est vérifié par le code.")
        etat["regimes"] = st.pills(
            "Régime",
            list(REGIMES),
            selection_mode="multi",
            format_func=REGIMES.get,
            default=etat["regimes"],
            label_visibility="collapsed",
        )
    elif i == 2:
        st.markdown("**💰 Budget de la semaine**")
        etat["budget"] = st.slider("Budget (₪)", 50, 1000, etat["budget"], step=10, format="%d\u00a0₪")
        st.markdown("**🏠 Combien de personnes mangent ?**")
        etat["nb"] = st.segmented_control(
            "Personnes", list(PERSONNES), format_func=PERSONNES.get, default=etat["nb"], label_visibility="collapsed"
        )
    else:
        st.markdown("**⏱ Temps de cuisine maximum en semaine**")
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
