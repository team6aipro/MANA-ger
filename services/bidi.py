"""Texte hébreu dans une page française : isolation bidirectionnelle (un seul endroit pour tout le site)."""

import html
import re

_HEBREU = re.compile(r"[\u0590-\u05FF]")


def contient_hebreu(texte: str) -> bool:
    return bool(_HEBREU.search(texte or ""))


def hebreu(texte: str) -> str:
    """Isole un segment hébreu : <bdi> évite que la ponctuation et les chiffres se mélangent au texte français."""
    return f'<bdi lang="he" dir="rtl">{html.escape(texte)}</bdi>'


def isoler(texte: str) -> str:
    """Texte quelconque : le segment est isolé en hébreu s'il en contient, sinon laissé tel quel."""
    return hebreu(texte) if contient_hebreu(texte) else html.escape(texte)


def adresse(nom: str, adresse_rue: str) -> str:
    """« nom · adresse » : chaque partie est isolée pour que « האומן 15, תלפיות » reste dans le bon ordre."""
    return f"{isoler(nom)} · {isoler(adresse_rue)}"


def isoler_texte(texte: str) -> str:
    """Version « texte brut » (listes déroulantes, fichier .txt) : isolats Unicode RLI…PDI autour de l'hébreu."""
    return f"\u2067{texte}\u2069" if contient_hebreu(texte) else texte
