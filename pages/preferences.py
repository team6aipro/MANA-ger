import html

import streamlit as st

from components import theme
from core import contexte as cx
from core import db, donnees
from services import magasins, regles
from services import preferences as gouts

theme.etroite()

u = cx.utilisateur()
premiere_fois = db.lire_preferences(u["id"]) is None
theme.entete("Mon profil", "Ces réglages servent à choisir vos dîners et à vérifier votre budget.")
prefs = cx.preferences()
catalogue = donnees.catalogue()
_nom = prefs.get("prenom") or u["email"].split("@")[0]
_puces = [
    f"💰 {int(prefs['budget'])} ₪ / semaine",
    f"👥 {prefs['nb_personnes']} personne{'s' if prefs['nb_personnes'] > 1 else ''}",
    f"🚨 {len(prefs.get('allergenes', []))} allergie{'s' if len(prefs.get('allergenes', [])) > 1 else ''}",
    f"🚫 {len(prefs['a_eviter'])} ingrédient{'s' if len(prefs['a_eviter']) > 1 else ''} évité{'s' if len(prefs['a_eviter']) > 1 else ''}",
]
st.markdown(
    f'<div class="profil-hero"><div class="avatar-gros" aria-hidden="true">{html.escape(_nom[:1].upper())}</div>'
    f'<div><div class="profil-nom">{html.escape(_nom)}</div><ul class="puces-profil">'
    + "".join(f"<li>{p}</li>" for p in _puces)
    + "</ul></div></div>",
    unsafe_allow_html=True,
)

TYPES = {"parve": "🥕 Parvé", "halavi": "🧀 Halavi (lait)", "bassari": "🍗 Bassari (viande)"}
REGIMES = {"vegetarien": "🌱 Végétarien", "sans_gluten": "🌾 Sans gluten"}
TEMPS = {20: "20 min", 30: "30 min", 45: "45 min", 60: "1 h", 90: "Pas de limite"}
PERSONNES = {1: "🧍 Seul", 2: "👥 2", 3: "👥 3", 4: "👥 4"}

with st.form("prefs", border=False):
    with st.container(border=True):
        st.markdown("**👋 Votre prénom**")
        prenom = st.text_input(
            "Prénom", value=prefs.get("prenom", ""), max_chars=30, help="Pour vous accueillir : « Bonjour Johan »."
        )
        st.markdown("**🔤 Noms en hébreu**")
        afficher_hebreu = st.toggle(
            "Afficher les noms en hébreu",
            value=bool(prefs.get("afficher_hebreu", True)),
            help="Sous chaque produit de la liste de courses, comme sur les étiquettes du magasin.",
        )
    with st.container(border=True):
        st.markdown("**💰 Budget de la semaine**")
        budget = st.slider(
            "Budget (₪)", 50, 1000, int(prefs["budget"]), step=10, format="%d\u00a0₪", label_visibility="collapsed"
        )
        st.markdown("**🏠 Combien de personnes mangent ?**")
        nb = st.segmented_control(
            "Personnes",
            list(PERSONNES),
            format_func=PERSONNES.get,
            default=prefs["nb_personnes"],
            label_visibility="collapsed",
        )

    with st.container(border=True):
        st.markdown("**✡️ Cacherout : types de plats acceptés**")
        cacherout = st.pills(
            "Cacherout",
            list(TYPES),
            selection_mode="multi",
            format_func=TYPES.get,
            default=prefs["cacherout"],
            label_visibility="collapsed",
        )
        st.caption("Un plat ne mélange jamais viande et lait : c'est vérifié par le code.")
        st.markdown("**🥗 Régime**")
        regimes = st.pills(
            "Régime",
            list(REGIMES),
            selection_mode="multi",
            format_func=REGIMES.get,
            default=[r for r in REGIMES if prefs[r]],
            label_visibility="collapsed",
        )

    with st.container(border=True):
        st.markdown("**🚨 Allergies** · ces plats ne seront jamais proposés")
        allergenes = st.pills(
            "Allergies",
            list(regles.ALLERGENES),
            selection_mode="multi",
            format_func=regles.ALLERGENES.get,
            default=prefs.get("allergenes", []),
            label_visibility="collapsed",
        )
        st.markdown("**⏱ Temps de cuisine maximum**")
        temps_max = st.segmented_control(
            "Temps",
            list(TEMPS),
            format_func=TEMPS.get,
            default=prefs.get("temps_max") or 90,
            label_visibility="collapsed",
        )

    with st.container(border=True):
        st.markdown("**🚫 Ingrédients à éviter** · touchez pour exclure")
        a_eviter = []
        categories = {}
        for ing in catalogue.values():
            categories.setdefault(ing["categorie"], []).append(ing["id"])
        for cat, ids in categories.items():
            choix = st.pills(
                cat,
                ids,
                selection_mode="multi",
                format_func=lambda i: f'{catalogue[i]["emoji"]} {catalogue[i]["nom_fr"]}',
                default=[i for i in ids if i in prefs["a_eviter"]],
                key=f"eviter_{cat}",
            )
            a_eviter += choix

    with st.container(border=True):
        st.markdown("**🏪 Mes magasins** · le plus proche de chez vous")
        choix_magasins = {}
        for ch, nom_ch in donnees.CHAINES.items():
            liste = magasins.de_la_chaine(ch)
            ids = [m["id"] for m in liste]
            actuel = prefs.get("magasins", {}).get(ch)
            choix_magasins[ch] = st.selectbox(
                nom_ch,
                ids,
                index=ids.index(actuel) if actuel in ids else 0,
                format_func=lambda i, lst=liste: magasins.libelle(next(m for m in lst if m["id"] == i)),
            )
        st.caption(
            "Adresses publiées par les chaînes. Liste partielle pour l'instant "
            "(scripts/maj_magasins.py récupère la liste complète)."
        )

    envoye = st.form_submit_button("Enregistrer mon profil", type="primary", icon=":material/check:", width="stretch")

if envoye:
    if not cacherout:
        st.error("Choisissez au moins un type de plat (parvé, halavi ou bassari).")
    else:
        db.ecrire_preferences(
            u["id"],
            {
                **prefs,  # ne jamais perdre les réglages qui ne sont pas dans ce formulaire (allergènes, goûts…)
                "prenom": prenom.strip(),
                "afficher_hebreu": afficher_hebreu,
                "budget": float(budget),
                "nb_personnes": nb or 1,
                "cacherout": cacherout,
                "vegetarien": "vegetarien" in regimes,
                "sans_gluten": "sans_gluten" in regimes,
                "a_eviter": a_eviter,
                "allergenes": allergenes or [],
                "temps_max": None if temps_max in (None, 90) else temps_max,
                "magasins": choix_magasins,
            },
        )
        st.success("Profil enregistré ✔")
        if premiere_fois:
            st.page_link("pages/menu_semaine.py", label="Créer mon menu", icon=":material/arrow_forward:")
        else:
            st.caption("Les plats du menu qui ne correspondent plus à votre profil sont signalés dans le Menu.")


# --- Mes goûts : ce que l'appli a appris (modifiable) ---
st.markdown('<h2 class="titre-section">Mes goûts</h2>', unsafe_allow_html=True)
mes_interactions = db.interactions(u["id"])
resume = gouts.resume_gouts(gouts.profil(mes_interactions, cx.recettes(), catalogue), catalogue)
with st.container(border=True):
    if resume["aimes"]:
        st.markdown("**On a appris que vous aimez :** " + ", ".join(resume["aimes"]))
    else:
        st.write("Pas encore de goûts appris : swipez quelques recettes pour commencer.")
    if resume["evites"]:
        st.markdown("**Vous aimez moins :** " + ", ".join(resume["evites"]))
    with st.container(horizontal=True):
        st.page_link("pages/decouvrir.py", label="Découvrir des recettes", icon=":material/favorite:")
        st.page_link("pages/onboarding.py", label="Refaire le questionnaire", icon=":material/quiz:")
        with st.popover("Réinitialiser mes goûts", icon=":material/delete:"):
            st.write("Effacer tout ce que l'appli a appris ? Votre profil (allergies, budget…) est conservé.")
            if st.button("Oui, tout effacer", key="reset_gouts", icon=":material/delete:"):
                db.reinitialiser_gouts(u["id"])
                st.session_state.pop("swipe", None)
                st.rerun()
