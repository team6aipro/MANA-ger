import streamlit as st

from components import carte_recette, theme
from core import contexte as cx
from core import db, donnees
from services import bidi, calculs, magasins

theme.etroite()
prefs = cx.preferences()
semaine, plats = cx.menu_courant()
theme.entete("Liste de courses", "Quantités additionnées sur toute la semaine, rangées par rayon.")

supplements = db.supplements(cx.utilisateur()["id"], semaine) if plats is not None else []
if not plats and not supplements:
    theme.etat_vide(
        "🛒", "Rien à acheter pour l'instant", "Créez d'abord votre menu : la liste se remplit toute seule."
    )
    st.page_link("pages/menu_semaine.py", label="Créer mon menu", icon=":material/arrow_forward:")
    st.stop()

catalogue = donnees.catalogue()
recettes = cx.recettes()

sans_cuisines = st.toggle("Ne pas compter les plats déjà cuisinés", value=True)
a_acheter = [p for p in (plats or []) if not (sans_cuisines and p["cuisine"])]
besoins = calculs.fusionner(
    calculs.besoins_semaine(a_acheter, recettes, prefs["nb_personnes"]),
    *[
        calculs.besoins_recette(recettes[s["recette_id"]], s["portions"])
        for s in supplements
        if s["recette_id"] in recettes
    ],
)
if not besoins:
    st.success("Rien à acheter 🎉")
    st.stop()

if supplements:
    with st.expander(f"Recettes ajoutées à la main ({len(supplements)})"):
        for s in supplements:
            r = recettes.get(s["recette_id"])
            if r is None:
                continue
            st.button(
                f"Retirer « {r['nom']} » ({s['portions']} portions)",
                key=f"sup_{s['recette_id']}",
                icon=":material/delete:",
                on_click=db.retirer_supplement,
                args=(cx.utilisateur()["id"], semaine, s["recette_id"]),
            )

comp = calculs.comparer_chaines(besoins, catalogue, donnees.prix()["chaines"])
noms = list(donnees.CHAINES)
chaine = (
    st.segmented_control(
        "Magasin",
        noms,
        default=comp["moins_chere"] or noms[0],
        width="stretch",
        format_func=lambda c: ("🏆 " if c == comp["moins_chere"] else "") + donnees.CHAINES[c],
    )
    or noms[0]
)
pa = comp["paniers"][chaine]

coches = sum(st.session_state.get(f"achat_{semaine}_{ligne['id']}", False) for ligne in pa["lignes"])
pct = coches / len(pa["lignes"]) * 100 if pa["lignes"] else 0
st.markdown(
    '<div class="courses-hero">'
    f'<div class="eco-titre">Total chez {donnees.CHAINES[chaine]}</div>'
    f'<div class="eco-valeur">{cx.shekels(pa["total"])}</div>'
    f'<div class="jauge" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="{pct:.0f}" '
    f'aria-label="Produits mis dans le panier"><div class="ok" style="width:{pct:.0f}%"></div></div>'
    f'<p>{coches} / {len(pa["lignes"])} produits dans le panier</p>'
    + carte_recette.bloc_magasin(
        mag := magasins.trouver(chaine, prefs["magasins"].get(chaine)),
        magasins.lien_itineraire(mag) if mag else "",
    )
    + "</div>",
    unsafe_allow_html=True,
)
if mag:
    with st.container(horizontal=True, gap="small"):
        st.link_button("Itinéraire", magasins.lien_itineraire(mag), icon=":material/directions:", type="primary")
        st.link_button("Voir sur la carte", magasins.lien_carte(mag), icon=":material/map:")

# Rayons dans l'ordre du parcours du magasin, avec des noms de rayons.
RAYONS = [
    ("Légumes", "🥬 Fruits et légumes"),
    ("Viande & poisson", "🥩 Boucherie et poissonnerie"),
    ("Œufs & laitages", "🧀 Crèmerie"),
    ("Féculents", "🌾 Épicerie sèche"),
    ("Épicerie", "🫙 Épicerie"),
]
par_categorie: dict[str, list] = {}
for ligne in pa["lignes"]:
    par_categorie.setdefault(catalogue[ligne["id"]]["categorie"], []).append(ligne)
inconnues = [c for c in par_categorie if c not in dict(RAYONS)]
for categorie, nom_rayon in RAYONS + [(c, c) for c in sorted(inconnues)]:
    lignes = par_categorie.get(categorie)
    if not lignes:
        continue
    sous_total = sum(ligne["cout"] or 0 for ligne in lignes)
    with st.container(border=True):
        st.markdown(
            f'<div class="rayon"><b>{nom_rayon}</b><span>{cx.shekels(sous_total)}</span></div>', unsafe_allow_html=True
        )
        for ligne in lignes:
            prix = "prix inconnu" if ligne["cout"] is None else cx.shekels(ligne["cout"])
            st.checkbox(
                f"{catalogue[ligne['id']]['emoji']} **{ligne['nom']}** · {ligne['a_acheter']} · {prix}",
                key=f"achat_{semaine}_{ligne['id']}",
            )
            # Nom hébreu hors du libellé : une case à cocher ne peut pas porter lang="he".
            if ligne["nom_he"] and cx.preferences().get("afficher_hebreu", True):
                st.markdown(f'<div class="nom-he">{theme.hebreu(ligne["nom_he"])}</div>', unsafe_allow_html=True)

texte = f"Courses — {donnees.CHAINES[chaine]}\n" + "\n".join(
    f"[ ] {ligne['nom']}"
    + (
        f" / {bidi.isoler_texte(ligne['nom_he'])}"
        if ligne["nom_he"] and cx.preferences().get("afficher_hebreu", True)
        else ""
    )
    + f" : {ligne['a_acheter']}"
    for ligne in pa["lignes"]
)
st.download_button(
    "Télécharger la liste",
    texte,
    file_name=f"courses_{semaine}.txt",
    icon=":material/download:",
    width="stretch",
)
