"""Cohérence des données : catalogue, recettes, allergènes, prix."""

from core import donnees
from services import regles

CAT = donnees.catalogue()
RECETTES = donnees.recettes_base()


def test_toutes_les_recettes_de_base_sont_valides():
    for r in RECETTES:
        assert regles.erreurs_recette(r, CAT, 30 if r["source"] == "mealdb" else 12) == [], r["id"]


def test_recettes_assez_nombreuses_et_ids_uniques():
    ids = [r["id"] for r in RECETTES]
    assert len(ids) >= 40 and len(set(ids)) == len(ids)


def test_chaque_recette_a_un_type_et_une_cuisine():
    for r in RECETTES:
        assert r.get("type_plat") and r.get("cuisine"), r["id"]


def test_chaque_ingredient_declare_ses_allergenes_et_a_un_prix_partout():
    prix = donnees.prix()["chaines"]
    for i in CAT.values():
        assert isinstance(i.get("allergenes"), list), i["id"]
        assert set(i["allergenes"]) <= set(regles.ALLERGENES), i["id"]
        assert isinstance(i.get("principal"), bool), i["id"]
        for chaine in prix.values():
            assert i["id"] in chaine, i["id"]


def test_allergenes_connus():
    assert CAT["tahini"]["allergenes"] == ["sesame"]
    assert "lait" in CAT["feta"]["allergenes"] and "gluten" in CAT["pita"]["allergenes"]
    shak = next(r for r in RECETTES if r["id"] == "shakshuka")
    assert regles.allergenes(shak, CAT) == ["gluten", "oeufs"]
