"""Recettes importées de TheMealDB : nombre, photos et surtout règles de sécurité."""

import json
import re

import pytest

from core import config, db, donnees
from services import images, menu, regles

CAT = donnees.catalogue()
TOUTES = {r["id"]: r for r in donnees.recettes_base()}
IMPORTEES = [r for r in TOUTES.values() if r["source"] == "mealdb"]
PREFS = {**db.PREFS_DEFAUT, "cacherout": ["parve", "halavi", "bassari"]}


def test_au_moins_400_recettes_et_400_photos_differentes():
    assert len(TOUTES) >= 400 and len({r["nom"] for r in TOUTES.values()}) == len(TOUTES)
    photos = [images.chemin_photo(i) for i in TOUTES]
    contenus = {p.read_bytes() for p in photos if p}
    assert len(contenus) >= 400


def test_chaque_photo_importee_a_un_credit():
    credits = json.loads((config.DOSSIER_PHOTOS / "credits.json").read_text(encoding="utf-8"))
    assert all(r["id"] in credits for r in IMPORTEES)


def test_aucun_melange_viande_lait_ni_viande_poisson():
    for r in IMPORTEES:
        types = {CAT[i["id"]]["cacherout"] for i in r["ingredients"]}
        assert not {"bassari", "halavi"} <= types, r["nom"]
        if "bassari" in types:
            assert not any("poisson" in CAT[i["id"]]["allergenes"] for i in r["ingredients"]), r["nom"]


def test_aucun_ingredient_non_cacher():
    interdits = re.compile(
        r"\b(pork|bacon|ham|prawns?|shrimps?|squid|crab|lobster|mussels?|clams?|oysters?)\b(?! mush)", re.I
    )
    for r in IMPORTEES:
        assert not interdits.search(" ".join(r["etapes"])), r["nom"]


def test_produits_laitiers_declares():
    for i in CAT.values():
        assert (i["cacherout"] == "halavi") == ("lait" in i["allergenes"]), i["id"]


@pytest.mark.parametrize("allergene", list(regles.ALLERGENES))
def test_allergene_jamais_propose(allergene):
    for rid in menu.candidats(TOUTES, {**PREFS, "allergenes": [allergene]}, CAT):
        assert allergene not in regles.allergenes(TOUTES[rid], CAT)


def test_allergene_cite_dans_les_etapes_compte():
    r = {"ingredients": [{"id": "riz", "quantite": 50}], "allergenes_en_plus": ["gluten"]}
    assert regles.allergenes(r, CAT) == ["gluten"] and not regles.proprietes(r, CAT)["sans_gluten"]


def test_desserts_et_accompagnements_jamais_au_diner():
    assert {menu.genre(r) for r in IMPORTEES} == {"diner", "dessert", "accompagnement"}
    assert all(menu.genre(TOUTES[i]) == "diner" for i in menu.candidats(TOUTES, PREFS, CAT))
