"""Thème : chargement du CSS unique et petits éléments partagés (en-tête, cartes, jauge)."""

import html
from functools import lru_cache

import streamlit as st

from core import config
from services import bidi

NOUVEL_ONGLET = '<span class="sr-only"> (s\'ouvre dans un nouvel onglet)</span>'


@lru_cache
def _css() -> str:
    return (config.DOSSIER_STYLES / "app.css").read_text(encoding="utf-8")


# Langue de la page = français (Streamlit met « en » par défaut) et détection du mode sombre :
# Streamlit change lui-même ses couleurs ; on lit la couleur de fond réelle de l'app pour
# poser data-mode="dark|light" sur <html>, que le CSS utilise (variables --fond, --carte…).
_SCRIPT = """
document.documentElement.lang = 'fr';
(function () {
  const racine = document.documentElement;
  function maj() {
    const app = document.querySelector('.stApp');
    const m = app && getComputedStyle(app).backgroundColor.match(/\\d+/g);
    if (!m) return;
    const clair = (0.299 * m[0] + 0.587 * m[1] + 0.114 * m[2]) / 255;
    const mode = clair < 0.5 ? 'dark' : 'light';
    if (racine.dataset.mode !== mode) racine.dataset.mode = mode;
  }
  maj();
  if (window.__modeInit) return;
  window.__modeInit = true;
  new MutationObserver(maj).observe(document.head, {childList: true});
  new MutationObserver(maj).observe(racine, {attributes: true, attributeFilter: ['class', 'style']});
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => setTimeout(maj, 200));
  setTimeout(maj, 300);
})();
"""


def appliquer() -> None:
    """Injecte le CSS, la langue et le mode clair/sombre."""
    st.html(f"<style>{_css()}</style>")
    st.html(f"<script>{_SCRIPT}</script>", unsafe_allow_javascript=True)


def etroite() -> None:
    """Page de formulaire : colonne étroite, plus confortable à lire qu'une grille large."""
    # Seul le contenu est étroit : l'en-tête et le bandeau gardent la largeur du site.
    st.html(
        '<style>[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > '
        "*:not(.st-key-entete_app, .st-key-bandeau_prix, .st-key-nav_bas, style):"
        "not(:has(.st-key-entete_app, .st-key-bandeau_prix, .st-key-nav_bas)) "
        "{max-width: 760px; margin-inline: auto; width: 100%;}</style>"
    )


def etat_vide(emoji: str, titre: str, texte: str) -> None:
    """Écran « il n'y a encore rien ici »."""
    st.markdown(
        f'<div class="vide-etat"><div class="grand" aria-hidden="true">{emoji}</div>'
        f"<h2>{html.escape(titre)}</h2><p>{html.escape(texte)}</p></div>",
        unsafe_allow_html=True,
    )


def squelettes(n: int = 3):
    """Cartes grises animées, à afficher pendant un chargement. Renvoie le conteneur : `.empty()` pour l'effacer."""
    place = st.empty()
    with place.container():
        st.markdown(
            '<div class="sr-only" role="status">Chargement en cours…</div>'
            + '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:.8rem" aria-hidden="true">'
            + '<div class="squelette"></div>' * n
            + "</div>",
            unsafe_allow_html=True,
        )
    return place


def deco(texte: str) -> str:
    """Emoji décoratif : caché aux lecteurs d'écran."""
    return f'<span aria-hidden="true">{texte}</span>'


def hebreu(texte: str) -> str:
    """Texte en hébreu, marqué comme tel (langue + sens de lecture)."""
    return bidi.hebreu(texte)


def entete(titre: str, sous_titre: str = "") -> None:
    st.markdown(
        f'<div class="entete"><h1>{titre}</h1>' + (f"<p>{sous_titre}</p>" if sous_titre else "") + "</div>",
        unsafe_allow_html=True,
    )


def carte(html_interne: str, classe: str = "") -> None:
    st.markdown(f'<div class="carte {classe}">{html_interne}</div>', unsafe_allow_html=True)


def jauge_budget(cout: float, budget: float, texte_cout: str, texte_reste: str) -> None:
    ratio = 0 if budget <= 0 else cout / budget
    classe = "ok" if ratio <= 0.85 else ("alerte" if ratio <= 1 else "depasse")
    reste = budget - cout
    phrase = (
        f'<span class="vert">Il reste {texte_reste}</span>'
        if reste >= 0
        else f'<span class="rouge">Dépassement de {texte_reste}</span>'
    )
    pct = min(ratio, 1) * 100
    carte(
        f'<div class="carte-titre">Coût du menu</div>'
        f'<div class="carte-valeur">{texte_cout}</div>'
        f'<div class="jauge" role="progressbar" aria-valuemin="0" aria-valuemax="100" '
        f'aria-valuenow="{pct:.0f}" aria-label="Part du budget utilisée">'
        f'<div class="{classe}" style="width:{pct:.0f}%"></div></div>'
        f'<div class="carte-sous">{phrase} sur votre budget</div>'
    )


def badge_budget(cout: float, budget: float, texte_cout: str, texte_budget: str) -> None:
    """Pastille compacte « 138 ₪ / 200 ₪ » (le détail des coûts est sur la page Menu)."""
    ratio = 0 if budget <= 0 else cout / budget
    classe = "ok" if ratio <= 0.85 else ("alerte" if ratio <= 1 else "depasse")
    etat = "dans le budget" if ratio <= 1 else "au-dessus du budget"
    st.markdown(
        f'<div class="badge-budget {classe}" role="status"><b>{texte_cout}</b> / {texte_budget}'
        f'<span class="sr-only"> : {etat}</span></div>',
        unsafe_allow_html=True,
    )


EXPLICATION_DEUX_PRIX = (
    "En magasin on achète des paquets entiers (un sac de riz d'1 kg, une boîte de 12 œufs…). "
    "« Courses à acheter » est ce que vous payez à la caisse. « Valeur des repas » ne compte que la part "
    "mangée cette semaine : le reste des paquets vous sert pour d'autres repas."
)


def info(libelle: str, texte: str) -> str:
    """Petit dépliant ⓘ (clavier et lecteur d'écran compris) : `libelle` est le titre, `texte` l'explication."""
    return (
        f'<details class="info"><summary><span aria-hidden="true">ⓘ</span> {html.escape(libelle)}</summary>'
        f"<p>{html.escape(texte)}</p></details>"
    )


def resume_semaine(
    courses: float, valeur: float, budget: float, nb_vege: int, nb_plats: int, nb_cuisines: int, fmt, fmt_approx
) -> None:
    """3 tuiles en haut du menu : courses à acheter (avec le budget), valeur des repas, plats végétariens."""
    ratio = 0 if budget <= 0 else courses / budget
    classe = "ok" if ratio <= 0.85 else ("alerte" if ratio <= 1 else "depasse")
    reste = budget - courses
    pct = min(ratio, 1) * 100
    phrase = (
        f'<span class="vert">Il reste {fmt(reste)} sur votre budget de {fmt(budget)}</span>'
        if reste >= 0
        else f'<span class="rouge">Dépassement de {fmt(-reste)} sur votre budget de {fmt(budget)}</span>'
    )
    st.markdown(
        '<div class="resume">'
        f'<div class="carte"><div class="carte-titre">Courses à acheter</div><div class="carte-valeur">{fmt(courses)}</div>'
        f'<div class="jauge" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="{pct:.0f}" '
        f'aria-label="Part du budget utilisée"><div class="{classe}" style="width:{pct:.0f}%"></div></div>'
        f'<div class="carte-sous">{phrase}</div></div>'
        f'<div class="carte"><div class="carte-titre">Valeur des {nb_plats} repas</div>'
        f'<div class="carte-valeur">{fmt_approx(valeur)}</div>'
        '<div class="carte-sous">Le reste des paquets vous sert pour d\'autres repas.</div>'
        + info("Pourquoi deux prix ?", EXPLICATION_DEUX_PRIX)
        + "</div>"
        f'<div class="carte"><div class="carte-titre">Plats végétariens</div>'
        f'<div class="carte-valeur">{nb_vege} / {nb_plats}</div>'
        f'<div class="carte-sous">{nb_cuisines} dîner{"s" if nb_cuisines > 1 else ""} déjà cuisiné'
        f'{"s" if nb_cuisines > 1 else ""}</div></div>'
        "</div>",
        unsafe_allow_html=True,
    )
