"""Photos des plats : lecture, redimensionnement, cache et crédits.

Les crédits (auteur, licence, page) sont dans la table `photos` de la base : on les enregistre
une seule fois, au téléchargement (scripts/telecharger_photos.py).
"""

import base64
import html
import io
import json
from functools import lru_cache
from pathlib import Path

import streamlit as st

from core import config, db

EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")
LARGEUR_VIGNETTE = 240  # carré de la liste (affiché à ~76 px, ×3 pour les écrans denses)
LARGEUR_BANNIERE = 900  # fiche recette
LARGEUR_CARTE = 640  # carte du swipe et de la grille


def chemin_photo(id_recette: str) -> Path | None:
    for ext in EXTENSIONS:
        f = config.DOSSIER_PHOTOS / f"{id_recette}{ext}"
        if f.exists():
            return f
    return None


@st.cache_data(show_spinner=False)
def _redimensionner(chemin: str, _date_modif: float, largeur: int) -> str:
    """Photo réduite en JPEG (données `data:` prêtes pour <img>). La date fait partie de la clé du cache."""
    from PIL import Image

    with Image.open(chemin) as im:
        im = im.convert("RGB")
        if im.width > largeur:
            im = im.resize((largeur, round(im.height * largeur / im.width)), Image.LANCZOS)
        tampon = io.BytesIO()
        im.save(tampon, "JPEG", quality=80, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(tampon.getvalue()).decode()


def data_uri(id_recette: str, largeur: int = LARGEUR_CARTE) -> str | None:
    """URI `data:` de la photo réduite, ou None s'il n'y a pas de photo."""
    f = chemin_photo(id_recette)
    return None if f is None else _redimensionner(str(f), f.stat().st_mtime, largeur)


@lru_cache(maxsize=1)
def _credits_anciens() -> dict:
    """Ancien format (credits.json) : utilisé si la base ne contient pas encore la photo."""
    f = config.DOSSIER_PHOTOS / "credits.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    except (ValueError, OSError):
        return {}


def credit(id_recette: str) -> dict | None:
    """{"auteur", "licence", "page", "source"} ou None."""
    if chemin_photo(id_recette) is None:
        return None
    c = db.lire_photo(id_recette) or _credits_anciens().get(id_recette)
    if not c:
        return None
    return {
        "auteur": c["auteur"],
        "licence": c["licence"],
        "page": c.get("page", ""),
        "source": c.get("source", "wikimedia"),
    }


NOMS_SOURCES = {
    "wikimedia": "Wikimedia Commons",
    "unsplash": "Unsplash",
    "pexels": "Pexels",
    "themealdb": "",
    "local": "",
}


def credit_html(id_recette: str, nouvel_onglet: str) -> str:
    c = credit(id_recette)
    if not c:
        return ""
    source = NOMS_SOURCES.get(c["source"], c["source"])
    lien = html.escape(c["page"]) if c["page"].startswith("https://") else ""
    detail = f'{html.escape(c["licence"])}{", " + source if source else ""}'
    cible = f'<a href="{lien}" target="_blank" rel="noopener">{detail}{nouvel_onglet}</a>' if lien else detail
    return f'<div class="credit">Photo : {html.escape(c["auteur"])} · {cible}</div>'
