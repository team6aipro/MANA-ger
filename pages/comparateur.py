import streamlit as st

from components import carte_recette, theme
from core import contexte as cx
from core import donnees
from services import calculs, magasins

prefs = cx.preferences()
semaine, plats = cx.menu_courant()
theme.entete("Où faire mes courses ?", "Le même panier, dans les 3 chaînes.")

if not plats:
    st.info("Créez d'abord votre menu.")
    st.page_link("pages/menu_semaine.py", label="Créer mon menu", icon=":material/arrow_forward:")
    st.stop()

catalogue = donnees.catalogue()
besoins = calculs.besoins_semaine(plats, cx.recettes(), prefs["nb_personnes"])
comp = calculs.comparer_chaines(besoins, catalogue, donnees.prix()["chaines"])
if not comp["moins_chere"]:
    st.warning("Impossible de comparer : il manque des prix ou le menu est vide.")
    st.stop()

meilleur = comp["paniers"][comp["moins_chere"]]["total"]
st.markdown(
    '<div class="eco-hero"><div class="eco-titre">Votre économie cette semaine</div>'
    f'<div class="eco-valeur">{cx.shekels(comp["economie"])}</div>'
    f'<p>en allant chez <b>{donnees.CHAINES[comp["moins_chere"]]}</b> plutôt que chez '
    f'{donnees.CHAINES[comp["plus_chere"]]}</p></div>',
    unsafe_allow_html=True,
)

medailles = ["🥇", "🥈", "🥉"]
classement = sorted(
    donnees.CHAINES, key=lambda ch: (bool(comp["paniers"][ch]["manquants"]), comp["paniers"][ch]["total"])
)
plus_cher = max(comp["paniers"][ch]["total"] for ch in classement) or 1
cartes = []
for n, ch in enumerate(classement):
    pa = comp["paniers"][ch]
    if pa["manquants"]:
        ecart = f"{len(pa['manquants'])} produit(s) sans prix : non classé"
    elif n == 0:
        ecart = "le moins cher"
    else:
        ecart = f"+{cx.shekels(pa['total'] - meilleur)}"
    m = magasins.trouver(ch, prefs["magasins"].get(ch))
    largeur = max(pa["total"] / plus_cher * 100, 8)
    cartes.append(
        f'<article class="magasin-carte{" gagnant" if n == 0 else ""}">'
        f'<div class="rang"><span class="medaille" aria-hidden="true">{medailles[n] if not pa["manquants"] else "⚠️"}</span>'
        + (f'<span class="sr-only">Rang {n + 1} :</span>' if not pa["manquants"] else "")
        + f'<span class="nom">{donnees.CHAINES[ch]}</span></div>'
        f'<div class="prix-gros">{cx.shekels(pa["total"])}</div>'
        f'<div class="barre" aria-hidden="true"><div style="width:{largeur:.0f}%"></div></div>'
        f'<div class="ecart-ligne">{ecart}</div>'
        + carte_recette.bloc_magasin(m, magasins.lien_itineraire(m) if m else "")
        + "</article>"
    )
st.markdown(f'<div class="podium">{"".join(cartes)}</div>', unsafe_allow_html=True)

reste = prefs["budget"] - meilleur
st.caption(
    f"Budget : {cx.shekels(prefs['budget'])} · "
    + (f"il reste {cx.shekels(reste)}" if reste >= 0 else f"dépassé de {cx.shekels(-reste)}")
    + " · Promotions « membres du club » non prises en compte. "
    "Changez de magasin dans votre Profil."
)

with st.expander("Détail produit par produit"):
    lignes = []
    for i, ligne in enumerate(comp["paniers"][classement[0]]["lignes"]):
        rangee = {"Produit": f'{catalogue[ligne["id"]]["emoji"]} {ligne["nom"]}', "Quantité": ligne["a_acheter"]}
        for ch, nom in donnees.CHAINES.items():
            cout = comp["paniers"][ch]["lignes"][i]["cout"]
            rangee[nom] = "prix inconnu" if cout is None else cx.shekels(cout)
        lignes.append(rangee)
    # Prix déjà mis en forme (virgule décimale) : le tableau n'a pas besoin de les trier.
    st.dataframe(lignes, hide_index=True, width="stretch")
