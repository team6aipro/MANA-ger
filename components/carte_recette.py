"""Cartes de plats : visuel (photo ou illustration), carte du menu, bloc magasin."""

import html

from services import bidi, images, magasins

from .badges import chips
from .theme import NOUVEL_ONGLET, deco


def _mini_emojis(recette: dict, catalogue: dict, n: int) -> str:
    return "".join(catalogue[i["id"]].get("emoji", "") for i in recette["ingredients"][:n] if i["id"] in catalogue)


def visuel(recette: dict | None, cacherout: str, catalogue: dict) -> str:
    """Carré illustré d'un plat : photo si disponible, sinon dégradé + emoji (image par défaut)."""
    if recette is None:
        return '<div class="plat-visuel t-vide" aria-hidden="true"><span class="e">🍽️</span></div>'
    photo = images.data_uri(recette["id"], images.LARGEUR_VIGNETTE)
    if photo:
        return (
            f'<div class="plat-visuel t-{cacherout}" aria-hidden="true"><img alt="" loading="lazy" '
            f'src="{photo}"></div>'
        )
    return (
        f'<div class="plat-visuel t-{cacherout}" aria-hidden="true"><span class="e">{recette.get("emoji", "🍽️")}</span>'
        f'<span class="mini">{_mini_emojis(recette, catalogue, 3)}</span></div>'
    )


def visuel_grand(recette: dict, catalogue: dict) -> str:
    """Contenu de la bannière d'une fiche recette (photo avec texte alternatif, ou illustration)."""
    photo = images.data_uri(recette["id"], images.LARGEUR_BANNIERE)
    if photo:
        return f'<img alt="Photo du plat : {html.escape(recette["nom"])}" src="{photo}">'
    return (
        f'<span class="e" aria-hidden="true">{recette.get("emoji", "🍽️")}</span>'
        f'<span class="mini" aria-hidden="true">{_mini_emojis(recette, catalogue, 5)}</span>'
    )


def credit_photo(id_recette: str) -> str:
    return images.credit_html(id_recette, NOUVEL_ONGLET)


def bloc_magasin(m: dict | None, lien_itineraire: str = "") -> str:
    """Ligne « adresse + itinéraire » d'un magasin (adresse publiée par la chaîne)."""
    if m is None:
        return ""
    lien = (
        f'<a href="{lien_itineraire}" target="_blank" rel="noopener">{deco("📍 ")}Itinéraire'
        f'<span class="sr-only"> vers ce magasin avec Google Maps</span>{NOUVEL_ONGLET}</a>'
        if lien_itineraire
        else ""
    )
    return (
        f'<div class="magasin"><span style="flex:1"><span class="sr-only">Adresse : </span>'
        f'<span class="adresse">{bidi.isoler(magasins.adresse_complete(m))}</span></span>{lien}</div>'
    )


def carte_plat(
    jour: str,
    recette: dict | None,
    props: dict | None,
    catalogue: dict,
    prix: str = "",
    cuisine: bool = False,
    sous_prix: str = "",
) -> str:
    """HTML complet de l'en-tête d'une carte de plat."""
    if recette is None:
        return (
            f'<div class="plat">{visuel(None, "vide", catalogue)}<div class="plat-info">'
            f'<div class="plat-jour">{jour}</div><h3 class="plat-nom fait">Pas de dîner prévu</h3>'
            "</div></div>"
        )
    nom = html.escape(recette["nom"])  # le nom peut venir de l'IA : on l'échappe
    coche = (deco("✅ ") + '<span class="sr-only">Déjà cuisiné : </span>') if cuisine else ""
    return (
        f'<div class="plat">{visuel(recette, props["cacherout"], catalogue)}'
        f'<div class="plat-info">'
        + (f'<div class="plat-jour">{jour}</div>' if jour else "")
        + f'<h3 class="plat-nom{" fait" if cuisine else ""}">{coche}{nom}</h3>'
        f'{chips(props, recette.get("minutes"), recette.get("source") == "ia")}</div>'
        + (
            f'<div class="plat-prix"><span class="sr-only">Coût : </span>{prix}<small>{sous_prix}</small></div>'
            if prix
            else ""
        )
        + "</div>"
    )


def carte_jour(
    jour: str,
    recette: dict | None,
    props: dict | None,
    catalogue: dict,
    cout: str = "",
    cuisine: bool = False,
    aujourdhui: bool = False,
    raison: str = "",
) -> str:
    """Carte d'un jour du menu : grande photo, badge du jour, titre, étiquettes, durée et coût."""
    suite = " · ce soir" if aujourdhui else ""
    badge = f'<span class="jour-badge{" auj" if aujourdhui else ""}">{jour}{suite}</span>'
    if recette is None:
        return (
            f'<div class="photo-carte vide t-vide" aria-hidden="true"><span class="e">🍽️</span>{badge}</div>'
            f'<div class="corps-carte"><h3 class="fait">Pas de dîner prévu</h3></div>'
        )
    nom = html.escape(recette["nom"])  # le nom peut venir de l'IA : on l'échappe
    photo = images.data_uri(recette["id"], images.LARGEUR_CARTE)
    if photo:
        fond = f'<img alt="Photo du plat : {nom}" loading="lazy" src="{photo}">'
        classe = ""
    else:
        fond = (
            f'<span class="e" aria-hidden="true">{recette.get("emoji", "🍽️")}</span>'
            f'<span class="mini" aria-hidden="true">{_mini_emojis(recette, catalogue, 3)}</span>'
        )
        classe = f" t-{props['cacherout']}"
    fait = '<span class="fait-badge">✔ Cuisiné</span>' if cuisine else ""
    minutes = recette.get("minutes")
    meta = (
        f'<div class="meta"><span>{deco("⏱ ")}<span class="sr-only">Durée : </span>{minutes} min</span>'
        if minutes
        else '<div class="meta">'
    )
    meta += (
        f'<span class="cout"><span class="sr-only">Coût par portion : </span>{cout}</span>' if cout else ""
    ) + "</div>"
    return (
        f'<div class="photo-carte{classe}">{fond}{badge}{fait}</div>'
        f'<div class="corps-carte"><h3{" class=fait" if cuisine else ""}>{nom}</h3>'
        f'{chips(props, None, recette.get("source") == "ia")}{meta}'
        + (f'<div class="raison">{deco("💡 ")}{html.escape(raison)}</div>' if raison else "")
        + "</div>"
    )
