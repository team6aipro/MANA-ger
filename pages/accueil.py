import html
from datetime import date

import streamlit as st

from components import carte_recette, fiche, theme
from core import contexte as cx
from core import db, donnees
from services import calculs, magasins, menu, regles

u = cx.utilisateur()
prefs = db.lire_preferences(u["id"])
prenom = ((prefs or {}).get("prenom") or "").strip() or u["nom"].split("@")[0].split(" ")[0].capitalize()
theme.entete(f"Bonjour {prenom} 👋", "Voici votre semaine en un coup d'œil.")
if prefs is None:
    theme.etat_vide(
        "👋", "Bienvenue !", "Commençons par votre profil : budget, personnes et préférences, en 30 secondes."
    )
    st.page_link("pages/onboarding.py", label="C'est parti", icon=":material/arrow_forward:")
    st.stop()

semaine, plats = cx.menu_courant()
if not plats:
    theme.etat_vide("🍽️", "Votre menu de la semaine vous attend", "7 dîners choisis selon votre budget et vos goûts.")
    st.page_link("pages/menu_semaine.py", label="Créer mon menu", icon=":material/arrow_forward:")
    st.stop()

catalogue = donnees.catalogue()
recettes = cx.recettes()
aujourdhui = (date.today().weekday() + 1) % 7  # dimanche = 0, comme en Israël
prix_chaines = donnees.prix()["chaines"]

# --- Progression de la semaine : une pastille par jour ---
pastilles = []
for i, p in enumerate(plats):
    if p["recette_id"] is None:
        etat, texte = "vide", "pas de dîner"
    elif p["cuisine"]:
        etat, texte = "fait", "cuisiné"
    else:
        etat, texte = "prevu", "prévu"
    auj = " auj" if i == aujourdhui else ""
    suite = ", aujourd'hui" if i == aujourdhui else ""
    pastilles.append(
        f'<li class="jour-pastille {etat}{auj}"><span aria-hidden="true">{menu.JOURS[i][:3]}</span>'
        f'<span class="sr-only">{menu.JOURS[i]} : {texte}{suite}</span>'
        f'<b aria-hidden="true">{"✔" if etat == "fait" else ("·" if etat == "vide" else "")}</b></li>'
    )
nb_plats = sum(p["recette_id"] is not None for p in plats)
nb_cuisines = sum(p["recette_id"] is not None and p["cuisine"] for p in plats)
besoins = calculs.besoins_semaine(plats, recettes, prefs["nb_personnes"])
comp = calculs.comparer_chaines(besoins, catalogue, prix_chaines)

# --- Héros : le dîner de ce soir en grand ---
plat = plats[aujourdhui]
recette = recettes.get(plat["recette_id"])
if recette:
    props = regles.proprietes(recette, catalogue)
    cout = cx.cout_portion_txt(recette, catalogue, prix_chaines)
    st.markdown(
        f'<section class="soir t-{props["cacherout"]}" aria-label="Dîner de ce soir">'
        f'<div class="soir-visuel">{carte_recette.visuel_grand(recette, catalogue)}</div>'
        '<div class="soir-texte"><span class="soir-etiquette">Ce soir · '
        f"{menu.JOURS[aujourdhui]}</span>"
        f"<h2>{html.escape(recette['nom'])}</h2>"
        f"<p>{html.escape(recette.get('description', ''))}</p>"
        f'<ul class="soir-infos"><li>⏱ {recette.get("minutes", "?")} min</li><li>💰 {cout} par portion</li>'
        f"<li>{'✅ Déjà cuisiné' if plat['cuisine'] else '🍽️ À cuisiner'}</li></ul></div></section>",
        unsafe_allow_html=True,
    )
    with st.container(key="actions_accueil"):
        if st.button("Voir la recette de ce soir", icon=":material/menu_book:", type="primary"):
            fiche.ouvrir(recette, prefs["nb_personnes"], catalogue, cout, semaine, True)
else:
    theme.etat_vide("🌙", "Pas de dîner prévu ce soir", "Ajoutez-en un depuis le menu.")

# --- Trois chiffres clés ---
tuiles = []
if comp["moins_chere"]:
    total = comp["paniers"][comp["moins_chere"]]["total"]
    m = magasins.trouver(comp["moins_chere"], prefs["magasins"].get(comp["moins_chere"]))
    pct = min(total / prefs["budget"], 1) * 100 if prefs["budget"] else 0
    tuiles.append(
        f'<div class="kpi"><span class="kpi-e" aria-hidden="true">💰</span><small>Courses de la semaine</small>'
        f"<b>{cx.shekels(total)}</b>"
        f'<div class="jauge" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="{pct:.0f}" '
        f'aria-label="Part du budget"><div class="ok" style="width:{pct:.0f}%"></div></div>'
        f"<em>sur {cx.shekels(prefs['budget'])} de budget</em></div>"
    )
    tuiles.append(
        f'<div class="kpi"><span class="kpi-e" aria-hidden="true">🏆</span><small>Magasin conseillé</small>'
        f"<b>{html.escape(donnees.CHAINES[comp['moins_chere']])}</b>"
        f"<em>{cx.shekels(comp['economie'])} économisés</em>"
        + (f'<a href="{magasins.lien_itineraire(m)}" target="_blank" rel="noopener">Itinéraire ↗</a>' if m else "")
        + "</div>"
    )
tuiles.append(
    f'<div class="kpi"><span class="kpi-e" aria-hidden="true">👨‍🍳</span><small>Dîners cuisinés</small>'
    f"<b>{nb_cuisines} / {nb_plats}</b>"
    f'<div class="jauge" role="progressbar" aria-valuemin="0" aria-valuemax="100" '
    f'aria-valuenow="{(nb_cuisines / nb_plats * 100) if nb_plats else 0:.0f}" aria-label="Dîners cuisinés">'
    f'<div class="ok" style="width:{(nb_cuisines / nb_plats * 100) if nb_plats else 0:.0f}%"></div></div>'
    "<em>cette semaine</em></div>"
)
st.markdown(f'<div class="kpis">{"".join(tuiles)}</div>', unsafe_allow_html=True)

# --- La semaine, jour par jour ---
jours = []
for i, p in enumerate(plats):
    r = recettes.get(p["recette_id"])
    etat = "vide" if r is None else ("fait" if p["cuisine"] else "prevu")
    texte = {"vide": "pas de dîner", "fait": "cuisiné", "prevu": "prévu"}[etat]
    auj = " auj" if i == aujourdhui else ""
    suite = ", aujourd'hui" if i == aujourdhui else ""
    nom_r = html.escape(r["nom"]) if r else "—"
    jours.append(
        f'<li class="jour-tuile {etat}{auj}"><span class="jt-jour" aria-hidden="true">{menu.JOURS[i][:3]}</span>'
        f'<span class="jt-e" aria-hidden="true">{(r or {}).get("emoji", "·")}</span>'
        f'<span class="jt-nom">{nom_r}</span>'
        f'<span class="sr-only">{menu.JOURS[i]} : {texte}{suite}</span></li>'
    )
st.markdown('<h2 class="titre-section">Votre semaine</h2>', unsafe_allow_html=True)
st.markdown(f'<ol class="semaine-grille" aria-label="Votre semaine">{"".join(jours)}</ol>', unsafe_allow_html=True)

with st.container(key="raccourcis"):
    st.page_link("pages/menu_semaine.py", label="Voir le menu", icon=":material/restaurant:")
    st.page_link("pages/courses.py", label="Liste de courses", icon=":material/shopping_cart:")
    st.page_link("pages/recettes.py", label="Toutes les recettes", icon=":material/menu_book:")
    st.page_link("pages/decouvrir.py", label="Découvrir des recettes", icon=":material/favorite:")
