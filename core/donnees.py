"""Chargement des données : catalogue d'ingrédients, recettes de base, prix.

Les prix actuels sont FICTIFS (voir data/prix_fictifs.json).
"""

import json
from functools import lru_cache

from .config import CHAINES, DOSSIER_DATA  # noqa: F401  (réexportés : utilisés par les pages)


def _lire_json(nom: str) -> dict:
    with open(DOSSIER_DATA / nom, encoding="utf-8") as f:
        return json.load(f)


@lru_cache
def catalogue() -> dict[str, dict]:
    """Renvoie {id_ingredient: fiche_ingredient}."""
    fiches = {ing["id"]: ing for ing in _lire_json("catalogue.json")["ingredients"]}
    if (DOSSIER_DATA / "catalogue_import.json").exists():  # recettes importées (scripts/import_mealdb)
        fiches.update({ing["id"]: ing for ing in _lire_json("catalogue_import.json")["ingredients"]})
    return fiches


@lru_cache
def recettes_base() -> list[dict]:
    recettes = list(_lire_json("recettes_base.json")["recettes"])
    if (DOSSIER_DATA / "recettes_import.json").exists():
        recettes += _lire_json("recettes_import.json")["recettes"]
    return recettes


@lru_cache
def prix() -> dict:
    """Renvoie {"fictif": bool, "date": str, "chaines": {chaine: {id_ingredient: prix}}}.

    Pour un produit vendu au poids : prix au kg. Sinon : prix d'un paquet.
    Plus tard, cette fonction lira le cache des vrais prix (voir scripts/).
    """
    donnees = _lire_json("prix_fictifs.json")
    chaines = donnees["chaines"]
    if (DOSSIER_DATA / "prix_import.json").exists():
        extra = _lire_json("prix_import.json")["chaines"]
        chaines = {ch: {**produits, **extra.get(ch, {})} for ch, produits in chaines.items()}
    return {"fictif": donnees.get("fictif", True), "date": donnees.get("date", "?"), "chaines": chaines}
