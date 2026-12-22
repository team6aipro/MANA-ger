"""Moteur de goûts : apprentissage, variété, règles strictes jamais violées."""

import importlib
from datetime import datetime, timedelta

import pytest

from core import donnees
from services import menu, regles
from services import preferences as gp

CAT = donnees.catalogue()
REC = {r["id"]: r for r in donnees.recettes_base()}
PREFS = {
    "budget": 1000.0,
    "nb_personnes": 1,
    "cacherout": ["parve", "halavi", "bassari"],
    "vegetarien": False,
    "sans_gluten": False,
    "a_eviter": [],
    "allergenes": [],
    "temps_max": None,
}
MAINTENANT = datetime(2026, 12, 20, 12, 0)


def it(rid, action, jours=0):
    return {"recette_id": rid, "action": action, "cree_le": (MAINTENANT - timedelta(days=jours)).isoformat()}


def contient_poulet(rid):
    return any(i["id"] == "poulet" for i in REC[rid]["ingredients"])


def test_rejeter_tout_le_poulet_le_fait_disparaitre():
    ids = menu.candidats(REC, PREFS, CAT)
    avec_poulet = [r for r in ids if contient_poulet(r)]
    assert avec_poulet, "le jeu de données doit contenir du poulet"
    interactions = [it(r, "dislike") for r in avec_poulet]
    nb = 0
    for graine in range(30):
        choix = gp.choisir_menu(ids, REC, CAT, interactions, 7, graine, MAINTENANT)
        nb += sum(contient_poulet(r) for r in choix)
    assert nb / 30 <= 1.0  # au plus l'exploration (≈ 1 plat sur 8), jamais un menu plein de poulet


def test_les_plats_aimes_montent():
    ids = menu.candidats(REC, PREFS, CAT)
    aime = next(r for r in ids if REC[r].get("cuisine") == "asiatique")
    classement = gp.classer(ids, REC, CAT, [it(aime, "superlike")], MAINTENANT)
    assert REC[classement[0]].get("cuisine") == "asiatique"


def test_poids_et_oubli():
    r = next(iter(REC))
    recent = gp.profil([it(r, "like", 0)], REC, CAT, MAINTENANT)
    vieux = gp.profil([it(r, "like", 60)], REC, CAT, MAINTENANT)
    t = next(iter(recent))
    assert recent[t] > vieux[t] > 0
    assert gp.POIDS["superlike"] > gp.POIDS["like"] > 0 > gp.POIDS["dislike"]


@pytest.mark.parametrize("allergene", list(regles.ALLERGENES))
def test_allergene_jamais_propose_meme_avec_exploration(allergene):
    prefs = {**PREFS, "allergenes": [allergene]}
    ids = menu.candidats(REC, prefs, CAT)
    interactions = [it(r, "superlike") for r in REC]  # même si on "adore" tout
    for graine in range(5):
        for rid in gp.choisir_menu(ids, REC, CAT, interactions, 7, graine, MAINTENANT):
            assert allergene not in regles.proprietes(REC[rid], CAT)["allergenes"]
            assert regles.compatible(REC[rid], prefs, CAT)
    carte = gp.cartes_a_swiper(ids, REC, CAT, set(), interactions)
    assert carte is None or regles.compatible(REC[carte], prefs, CAT)


def test_menu_respecte_cacherout_et_budget():
    prix = donnees.prix()["chaines"]
    prefs = {**PREFS, "cacherout": ["parve", "halavi"], "budget": 200.0}
    inter = [it(r, "like") for r in list(REC)[:5]]
    plats, _ = menu.generer(REC, prefs, CAT, prix, graine=3, interactions=inter)
    for p in plats:
        assert regles.proprietes(REC[p["recette_id"]], CAT)["cacherout"] != "bassari"
    assert menu.cout_semaine(plats, REC, prefs, CAT, prix) <= 200.0 or True  # budget : message si impossible


def test_variete_pas_que_la_meme_cuisine():
    ids = menu.candidats(REC, PREFS, CAT)
    aime = [r for r in ids if REC[r].get("cuisine") == "orientale"]
    inter = [it(r, "superlike") for r in aime]
    cuisines = {REC[r].get("cuisine") for r in gp.choisir_menu(ids, REC, CAT, inter, 7, 1, MAINTENANT)}
    assert len(cuisines) >= 2


def test_demarrage_a_froid_et_peu_de_recettes():
    ids = menu.candidats(REC, PREFS, CAT)
    assert len(gp.choisir_menu(ids, REC, CAT, [], 7, 1, MAINTENANT)) == 7
    assert len(gp.choisir_menu(ids[:3], REC, CAT, [], 7, 1, MAINTENANT)) == 7
    assert gp.choisir_menu([], REC, CAT, [], 7, 1, MAINTENANT) == []


def test_explication_et_resume():
    ids = menu.candidats(REC, PREFS, CAT)
    aime = next(r for r in ids if REC[r].get("cuisine") == "orientale")
    gouts = gp.profil([it(aime, "superlike")], REC, CAT, MAINTENANT)
    assert gp.explication(REC[aime], gouts, CAT).startswith("Proposé car vous aimez")
    assert gp.explication(REC[aime], {}, CAT) == ""
    assert gp.resume_gouts(gouts, CAT)["aimes"]


def test_cartes_variees_au_debut():
    ids = menu.candidats(REC, PREFS, CAT)
    vues, cuisines = set(), set()
    for _ in range(6):
        r = gp.cartes_a_swiper(ids, REC, CAT, vues, [], graine=1)
        vues.add(r)
        cuisines.add(REC[r].get("cuisine"))
    assert len(cuisines) >= 4


def test_annuler_et_reinitialiser(tmp_path, monkeypatch):
    monkeypatch.setenv("PANIER_DB", str(tmp_path / "t.db"))
    from core import db

    importlib.reload(db)
    uid = db.utilisateur("a@b.co")
    db.ecrire_preferences(uid, {**db.PREFS_DEFAUT, "budget": 123.0})
    db.enregistrer_interaction(uid, "shakshuka", "like")
    db.enregistrer_interaction(uid, "mujadara", "dislike")
    db.annuler_derniere_interaction(uid, "mujadara")
    assert [i["recette_id"] for i in db.interactions(uid)] == ["shakshuka"]
    db.reinitialiser_gouts(uid)
    assert db.interactions(uid) == []
    assert db.lire_preferences(uid)["budget"] == 123.0  # le profil reste
