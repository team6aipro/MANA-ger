"""Formatage des dates et des prix, en français, sans dépendre de la locale du système."""

from datetime import date

NBSP = "\u00a0"  # espace insécable : le « ₪ » ne passe jamais seul à la ligne
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]  # date.weekday()
MOIS = [
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
]


def _en_date(jour: date | str) -> date:
    return date.fromisoformat(jour) if isinstance(jour, str) else jour


def date_longue(jour: date | str, annee: bool = False) -> str:
    """2026-12-20 -> « dimanche 20 décembre » (avec `annee=True` : « dimanche 20 décembre 2026 »)."""
    d = _en_date(jour)
    texte = f"{JOURS[d.weekday()]} {'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]}"
    return f"{texte} {d.year}" if annee else texte


def date_courte(jour: date | str) -> str:
    """2026-12-20 -> « 20 décembre »."""
    d = _en_date(jour)
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]}"


def semaine_du(jour: date | str) -> str:
    """« Semaine du dimanche 20 décembre »."""
    return f"Semaine du {date_longue(jour)}"


def nombre(x: float, decimales: int = 2) -> str:
    """Virgule décimale et espace insécable pour les milliers : 1234.5 -> « 1 234,50 »."""
    return f"{x:,.{decimales}f}".replace(",", NBSP).replace(".", ",")


def prix(x: float) -> str:
    """138.04 -> « 138,04 ₪ » (espace insécable avant le ₪)."""
    return f"{nombre(x)}{NBSP}₪"


def prix_arrondi(x: float) -> str:
    """Prix sans centimes pour les résumés : 138.04 -> « 138 ₪ »."""
    return f"{nombre(x, 0)}{NBSP}₪"


def approx(x: float) -> str:
    """« ≈ 38 ₪ » : valeur approximative."""
    return f"≈{NBSP}{prix_arrondi(x)}"
