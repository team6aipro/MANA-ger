"""Moteur de goûts : apprend ce que l'utilisateur aime et propose des plats. Logique pure, sans Streamlit.

Principe :
1. Chaque interaction (like, dislike, super like, plat cuisiné, changé, retiré…) a un poids ; plus elle est
   ancienne, moins elle compte (demi-vie de 30 jours : on change de goûts avec le temps).
2. Le poids d'une interaction est réparti sur les « traits » du plat : cuisine, type de plat, ingrédients
   principaux, cacherout. On obtient un profil {trait: poids}.
3. Le score d'une recette est la moyenne des poids de ses traits, + un bonus de variété.
4. Les règles strictes (allergènes, budget, cacherout, régime, temps) ne passent JAMAIS par ce moteur :
   seules les recettes déjà jugées compatibles par `regles.compatible` lui sont données.
"""

import random
from datetime import datetime

POIDS = {
    "superlike": 2.0,
    "like": 1.0,
    "cuisine": 1.5,
    "ouverte": 0.1,
    "change": -0.5,
    "retire": -1.0,
    "dislike": -1.0,
}
DEMI_VIE_JOURS = 30.0
PART_EXPLORATION = 0.12  # ~1 plat sur 8 est choisi au hasard : on découvre aussi de nouveaux goûts
PENALITE_RECENT_JOURS = 14  # un plat cuisiné récemment revient moins vite
POIDS_TRAIT = {"cuisine": 1.0, "type": 1.0, "ingr": 0.6, "cacherout": 0.3}

NOMS_CUISINE = {
    "orientale": "la cuisine orientale",
    "mediterraneenne": "la cuisine méditerranéenne",
    "asiatique": "la cuisine asiatique",
    "italienne": "la cuisine italienne",
    "francaise": "la cuisine française",
    "internationale": "les plats du monde",
    "israelienne": "la cuisine israélienne",
    "mexicaine": "la cuisine mexicaine",
}
NOMS_TYPE = {
    "riz_cereales": "les plats de riz et céréales",
    "pates": "les pâtes",
    "gratin_four": "les plats au four",
    "salade": "les salades",
    "sandwich_wrap": "les sandwichs et wraps",
    "mijote": "les plats mijotés",
    "poele": "les plats à la poêle",
    "oeufs": "les plats aux œufs",
    "soupe": "les soupes",
    "dessert": "les desserts",
    "accompagnement": "les pains et accompagnements",
}


def traits(recette: dict, catalogue: dict) -> list[str]:
    """Caractéristiques d'une recette : « cuisine:orientale », « type:soupe », « ingr:pois_chiches »…"""
    out = []
    if recette.get("cuisine") and recette["cuisine"] != "autre":
        out.append(f"cuisine:{recette['cuisine']}")
    if recette.get("type_plat") and recette["type_plat"] != "autre":
        out.append(f"type:{recette['type_plat']}")
    for ing in recette.get("ingredients", []):
        if catalogue.get(ing["id"], {}).get("principal"):
            out.append(f"ingr:{ing['id']}")
    return out


def _anciennete_jours(cree_le: str, maintenant: datetime) -> float:
    try:
        quand = datetime.fromisoformat(cree_le.replace("Z", "+00:00")).replace(tzinfo=None)
    except (ValueError, AttributeError):
        return 0.0
    return max((maintenant - quand).total_seconds() / 86400, 0.0)


def profil(interactions: list[dict], recettes: dict, catalogue: dict, maintenant: datetime | None = None) -> dict:
    """Profil de goûts : {trait: poids}. Positif = aimé, négatif = pas aimé."""
    maintenant = maintenant or datetime.now()
    resultat: dict[str, float] = {}
    for it in interactions:
        recette = recettes.get(it["recette_id"])
        poids = POIDS.get(it["action"])
        if recette is None or poids is None:
            continue
        oubli = 0.5 ** (_anciennete_jours(it["cree_le"], maintenant) / DEMI_VIE_JOURS)
        ts = traits(recette, catalogue)
        for t in ts:
            famille = t.split(":")[0]
            resultat[t] = resultat.get(t, 0.0) + poids * oubli * POIDS_TRAIT.get(famille, 1.0) / max(len(ts), 1) ** 0.5
    return resultat


def score(recette: dict, gouts: dict, catalogue: dict) -> float:
    """Plus le score est haut, plus le plat ressemble à ce que l'utilisateur aime."""
    ts = traits(recette, catalogue)
    if not ts:
        return 0.0
    return sum(gouts.get(t, 0.0) for t in ts) / len(ts) ** 0.5


def _recemment_cuisines(interactions: list[dict], maintenant: datetime) -> set[str]:
    return {
        i["recette_id"]
        for i in interactions
        if i["action"] == "cuisine" and _anciennete_jours(i["cree_le"], maintenant) < PENALITE_RECENT_JOURS
    }


def classer(
    ids: list[str], recettes: dict, catalogue: dict, interactions: list[dict], maintenant: datetime | None = None
) -> list[str]:
    """Trie des recettes (déjà compatibles) de la plus à la moins adaptée aux goûts."""
    maintenant = maintenant or datetime.now()
    gouts = profil(interactions, recettes, catalogue, maintenant)
    recents = _recemment_cuisines(interactions, maintenant)
    return sorted(
        ids,
        key=lambda r: score(recettes[r], gouts, catalogue) - (1.0 if r in recents else 0.0),
        reverse=True,
    )


def choisir_menu(
    ids: list[str],
    recettes: dict,
    catalogue: dict,
    interactions: list[dict],
    nombre: int = 7,
    graine: int | None = None,
    maintenant: datetime | None = None,
) -> list[str]:
    """Choisit `nombre` plats : on aime, mais varié, avec un peu d'exploration.

    Sans interaction (démarrage à froid), le tirage est simplement aléatoire.
    """
    rng = random.Random(graine)
    maintenant = maintenant or datetime.now()
    if not ids:
        return []
    if not interactions:
        melange = ids[:]
        rng.shuffle(melange)
        return [melange[i % len(melange)] for i in range(nombre)]

    gouts = profil(interactions, recettes, catalogue, maintenant)
    recents = _recemment_cuisines(interactions, maintenant)
    restants = ids[:]
    choisis: list[str] = []
    nb_explo = round(nombre * PART_EXPLORATION)
    while len(choisis) < nombre:
        if not restants:  # moins de recettes que de dîners : on recommence la liste
            restants = ids[:]
        explorer = len(choisis) >= nombre - nb_explo
        if explorer:
            choix = rng.choice(restants)
        else:

            def valeur(r: str) -> float:
                ts = set(traits(recettes[r], catalogue))
                # variété : on pénalise ce qui ressemble à un plat déjà choisi cette semaine
                deja = sum(len(ts & set(traits(recettes[c], catalogue))) for c in choisis)
                bruit = rng.random() * 0.05  # départage les égalités
                return score(recettes[r], gouts, catalogue) - 0.25 * deja - (1.0 if r in recents else 0.0) + bruit

            choix = max(restants, key=valeur)
        restants.remove(choix)
        choisis.append(choix)
    rng.shuffle(choisis)
    return choisis


def explication(recette: dict, gouts: dict, catalogue: dict, noms_ingredients: dict | None = None) -> str:
    """« Proposé car vous aimez … » : la raison la plus forte, ou chaîne vide s'il n'y en a pas."""
    candidats = []
    for t in traits(recette, catalogue):
        poids = gouts.get(t, 0.0)
        if poids > 0.5:
            famille, valeur = t.split(":", 1)
            if famille == "cuisine":
                nom = NOMS_CUISINE.get(valeur, valeur)
            elif famille == "type":
                nom = NOMS_TYPE.get(valeur, valeur)
            else:
                nom = catalogue.get(valeur, {}).get("nom_fr", valeur).lower()
            candidats.append((poids, nom))
    if not candidats:
        return ""
    return f"Proposé car vous aimez {max(candidats)[1]}"


def resume_gouts(gouts: dict, catalogue: dict, n: int = 5) -> dict:
    """Pour la section « Mes goûts » : ce qu'on a appris, en clair."""
    aimes, evites = [], []
    for t, poids in sorted(gouts.items(), key=lambda kv: kv[1], reverse=True):
        famille, valeur = t.split(":", 1)
        if famille == "cuisine":
            nom = NOMS_CUISINE.get(valeur, valeur)
        elif famille == "type":
            nom = NOMS_TYPE.get(valeur, valeur)
        elif famille == "ingr":
            nom = catalogue.get(valeur, {}).get("nom_fr", valeur).lower()
        else:
            continue
        if poids > 0.5:
            aimes.append(nom)
        elif poids < -0.5:
            evites.append(nom)
    return {"aimes": aimes[:n], "evites": list(reversed(evites))[:n]}


def cartes_a_swiper(
    ids: list[str],
    recettes: dict,
    catalogue: dict,
    deja_vues: set[str],
    interactions: list[dict],
    graine: int | None = None,
) -> str | None:
    """Prochaine carte du « Tinder de recettes » : d'abord de la variété, puis ce qui ressemble aux goûts.

    `ids` ne contient que des recettes compatibles avec les règles strictes (allergies comprises).
    """
    restantes = [r for r in ids if r not in deja_vues]
    if not restantes:
        return None
    rng = random.Random(graine)
    gouts = profil(interactions, recettes, catalogue)
    vues = [recettes[r] for r in deja_vues if r in recettes]
    vues_traits = [t for r in vues for t in traits(r, catalogue) if t.split(":")[0] in ("cuisine", "type")]

    def valeur(r: str) -> float:
        ts = traits(recettes[r], catalogue)
        nouveaute = sum(1 for t in ts if t.split(":")[0] in ("cuisine", "type") and t not in vues_traits)
        # au début on explore (nouveauté), puis on affine autour de ce qui plaît
        poids_gout = min(len(deja_vues) / 10, 1.0)
        return nouveaute * (1 - poids_gout) + score(recettes[r], gouts, catalogue) * poids_gout + rng.random() * 0.1

    return max(restantes, key=valeur)
