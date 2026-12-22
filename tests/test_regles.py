"""Règles strictes : allergènes, cacherout, temps, ingrédients détestés. JAMAIS d'exception."""

import pytest

from core import db, donnees
from services import regles

CAT = donnees.catalogue()
RECETTES = donnees.recettes_base()


def prefs(**extra):
    return {**db.PREFS_DEFAUT, **extra}


@pytest.mark.parametrize("allergene", sorted(regles.ALLERGENES))
def test_aucune_recette_avec_un_allergene_declare_nest_acceptee(allergene):
    for r in RECETTES:
        if regles.compatible(r, prefs(allergenes=[allergene]), CAT):
            assert allergene not in regles.allergenes(r, CAT), (r["id"], allergene)


def test_plusieurs_allergenes_et_il_reste_des_recettes():
    p = prefs(allergenes=["gluten", "lait", "oeufs", "sesame"])
    ok = [r for r in RECETTES if regles.compatible(r, p, CAT)]
    assert ok  # le catalogue reste utilisable
    for r in ok:
        assert not set(regles.allergenes(r, CAT)) & {"gluten", "lait", "oeufs", "sesame"}


def test_ingredient_sans_info_allergene_refuse_par_securite():
    cat = {**CAT, "mystere": {**CAT["riz"], "id": "mystere"}}
    del cat["mystere"]["allergenes"]
    rec = {"id": "x", "nom": "x", "ingredients": [{"id": "mystere", "quantite": 50}]}
    assert not regles.compatible(rec, prefs(allergenes=["lait"]), cat)
    assert regles.compatible(rec, prefs(), cat)  # sans allergène déclaré : pas de blocage


def test_temps_max_et_ingredient_deteste():
    long = next(r for r in RECETTES if r["minutes"] > 30)
    assert not regles.compatible(long, prefs(temps_max=30), CAT)
    poulet = next(r for r in RECETTES if any(i["id"] == "poulet" for i in r["ingredients"]))
    assert not regles.compatible(poulet, prefs(a_eviter=["poulet"]), CAT)


def test_cacherout_jamais_melange():
    for r in RECETTES:
        assert regles.proprietes(r, CAT)["cacherout"] != "melange_interdit", r["id"]
