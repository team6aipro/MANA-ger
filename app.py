"""Point d'entrée de l'application. Lancer avec :  streamlit run app.py"""

import streamlit as st

from components import theme
from core import auth, donnees
from core import contexte as cx

VERSION = "5"

st.set_page_config(page_title="Panier de la semaine", page_icon="🥙", layout="wide")
theme.appliquer()


def page_connexion():
    """Page d'accueil publique : une accroche, trois bénéfices, puis la connexion (tout centré)."""
    theme.etroite()
    st.markdown(
        """
<section class="heros" aria-labelledby="titre-heros">
  <p class="heros-sur">🥙 Panier de la semaine</p>
  <h1 id="titre-heros">Vos 7 dîners,<br><span>au meilleur prix de Jérusalem.</span></h1>
  <p class="heros-texte">Un menu pour la semaine selon votre budget, votre cacherout et vos goûts, puis la liste de courses
  dans le supermarché le moins cher.</p>
  <ul class="autocollants" aria-hidden="true"><li>🍳</li><li>🥗</li><li>🍗</li><li>🧆</li><li>🍝</li><li>🥙</li></ul>
</section>
<section aria-label="Les avantages">
  <ul class="avantages">
    <li><span aria-hidden="true">🎯</span><b>Sur mesure</b><small>Budget, allergies, cacherout : toujours respectés.</small></li>
    <li><span aria-hidden="true">💸</span><b>Moins cher</b><small>Shufersal, Rami Levy et Osher Ad comparés.</small></li>
    <li><span aria-hidden="true">❤️</span><b>À votre goût</b><small>Swipez des recettes, on apprend ce que vous aimez.</small></li>
  </ul>
</section>
""",
        unsafe_allow_html=True,
    )

    if auth.auth_configuree():
        st.button(
            "Continuer avec Google ou e-mail",
            type="primary",
            icon=":material/login:",
            on_click=st.login,
            width="stretch",
        )
        st.caption(
            "Pas encore de compte ? Le même bouton permet d'en créer un. "
            "Connexion sécurisée par Auth0 : l'application ne voit jamais votre mot de passe."
        )
    else:
        with st.container(border=True):
            st.markdown("**Essayer en mode démo** · saisissez une adresse e-mail")
            with st.form("demo", border=False):
                email = st.text_input("Votre e-mail", placeholder="prenom@exemple.com", label_visibility="collapsed")
                if st.form_submit_button("Entrer", type="primary", icon=":material/arrow_forward:", width="stretch"):
                    if "@" in email and "." in email.split("@")[-1]:
                        st.session_state["email_demo"] = email.strip().lower()
                        st.rerun()
                    else:
                        st.error("Cette adresse e-mail ne semble pas valide.")
            st.caption("Sans mot de passe : uniquement pour tester sur votre ordinateur, jamais en ligne.")


utilisateur = auth.utilisateur_courant()
if utilisateur is None:
    page_acc = st.Page("pages/accessibilite.py", title="Accessibilité", icon=":material/accessibility:")
    page = st.navigation(
        [st.Page(page_connexion, title="Connexion", icon="🔑", default=True), page_acc], position="hidden"
    )
    page.run()
    st.divider()
    with st.container(horizontal=True):
        st.page_link(page_acc, label="Accessibilité · הצהרת נגישות", icon=":material/accessibility:")
        st.caption(f"Version {VERSION}")
    st.stop()

st.session_state["utilisateur"] = utilisateur

pages = [
    st.Page("pages/accueil.py", title="Accueil", icon=":material/home:", default=True),
    st.Page("pages/menu_semaine.py", title="Menu", icon=":material/restaurant:"),
    st.Page("pages/recettes.py", title="Recettes", icon=":material/menu_book:"),
    st.Page("pages/comparateur.py", title="Prix", icon=":material/storefront:"),
    st.Page("pages/courses.py", title="Courses", icon=":material/shopping_cart:"),
    st.Page("pages/preferences.py", title="Profil", icon=":material/tune:"),
]
# Pages sans entrée dans la barre de navigation (on y arrive par un lien ou un bouton).
pages_cachees = [
    st.Page("pages/onboarding.py", title="Bienvenue", icon=":material/waving_hand:"),
    st.Page("pages/decouvrir.py", title="Découvrir", icon=":material/favorite:"),
]
page_acc = st.Page("pages/accessibilite.py", title="Accessibilité", icon=":material/accessibility:")
page = st.navigation(pages + pages_cachees + [page_acc], position="hidden")

# En-tête fixe (bureau) : logo, onglets, menu du compte. Barre du bas (téléphone) : 5 icônes, rien ne passe à la ligne.
ONGLETS = pages[:5]  # le Profil est dans le menu du compte (rond avec l'initiale)
initiale = (utilisateur.get("nom") or utilisateur["email"])[:1].upper()
with st.container(horizontal=True, vertical_alignment="center", key="entete_app", gap="small"):
    st.markdown(
        '<div class="logo-app"><span aria-hidden="true">🥙</span> Panier de la semaine</div>', unsafe_allow_html=True
    )
    with st.container(horizontal=True, key="onglets", gap="small", width="stretch"):
        for p in ONGLETS:
            with st.container(
                key="onglet_actif" if p.url_path == page.url_path else f"onglet_{p.url_path}", width="content"
            ):
                st.page_link(p, label=p.title, icon=p.icon)
    with st.popover(initiale, help=f"Mon compte ({utilisateur['email']})", key="compte"):
        st.caption(utilisateur["email"])
        st.page_link(pages[5], label="Profil", icon=":material/tune:")
        st.page_link(page_acc, label="Accessibilité", icon=":material/accessibility:")
        if st.button("Se déconnecter", icon=":material/logout:", type="tertiary", key="quitter"):
            auth.deconnexion()

with st.container(horizontal=True, key="nav_bas", gap="small"):
    for p in ONGLETS:
        with st.container(key="bas_actif" if p.url_path == page.url_path else f"bas_{p.url_path}"):
            st.page_link(p, label=p.title, icon=p.icon)

cx.bandeau_prix_fictifs()
page.run()
st.divider()
st.caption(f"Panier de la semaine · version {VERSION}" + (" · prix fictifs" if donnees.prix()["fictif"] else ""))
