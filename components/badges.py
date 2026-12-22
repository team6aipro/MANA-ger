"""Étiquettes (badges) d'une recette : cacherout, végé, sans gluten, durée, IA."""

from .theme import deco

NOMS_CACHEROUT = {"parve": "Parvé", "halavi": "Halavi", "bassari": "Bassari"}
DEFINITIONS = {
    "parve": "Parvé = ni lait ni viande",
    "halavi": "Halavi = à base de lait",
    "bassari": "Bassari = à base de viande",
}


def legende() -> str:
    """Petite légende des trois étiquettes (page Menu)."""
    puces = " · ".join(
        f'<span class="chip {k}">{NOMS_CACHEROUT[k]}</span> {v.split(" = ")[1]}' for k, v in DEFINITIONS.items()
    )
    return f'<p class="legende-badges">{puces}</p>'


def chips(props: dict, minutes: int | None = None, ia: bool = False) -> str:
    k = props["cacherout"]
    aide = DEFINITIONS.get(k, "")
    sens = aide.split(" = ")[1] if aide else ""
    out = [
        f'<span class="chip {k}" title="{aide}">{NOMS_CACHEROUT.get(k, "?")}'
        f'<span class="sr-only"> : {sens}</span></span>'
    ]
    if props["vegetarien"]:
        out.append(f'<span class="chip">{deco("🌱 ")}Végé<span class="sr-only">tarien</span></span>')
    if props["sans_gluten"]:
        out.append('<span class="chip">Sans gluten</span>')
    if minutes:
        out.append(f'<span class="chip">{deco("⏱ ")}<span class="sr-only">Durée : </span>{minutes} min</span>')
    if ia:
        out.append(f'<span class="chip">{deco("🤖 ")}<span class="sr-only">Recette créée par l\'</span>IA</span>')
    return f'<div class="chips">{"".join(out)}</div>'
