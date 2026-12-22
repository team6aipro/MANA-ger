"""Chaque page s'affiche sans erreur (test de fumée avec le framework de test de Streamlit)."""

import importlib
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

RACINE = Path(__file__).resolve().parent.parent
PAGES = sorted(p.name for p in (RACINE / "pages").glob("*.py"))


@pytest.fixture
def utilisateur(tmp_path, monkeypatch):
    monkeypatch.setenv("PANIER_DB", str(tmp_path / "t.db"))
    from core import db

    importlib.reload(db)
    return {"id": db.utilisateur("test@example.com"), "email": "test@example.com"}


def ouvrir(page: str, utilisateur: dict) -> AppTest:
    """Lance l'application complète (mode démo) puis ouvre la page : la navigation existe."""
    at = AppTest.from_file(str(RACINE / "app.py"), default_timeout=30)
    at.session_state["email_demo"] = utilisateur["email"]
    at.run()
    at.switch_page(f"pages/{page}").run()
    return at


@pytest.mark.parametrize("page", PAGES)
def test_page_sans_menu_ni_profil(page, utilisateur):
    at = ouvrir(page, utilisateur)
    assert not at.exception, [e.value for e in at.exception]


@pytest.mark.parametrize("page", PAGES)
def test_page_avec_menu(page, utilisateur):
    from core import db, donnees
    from services import menu

    prefs = dict(db.PREFS_DEFAUT, budget=400.0)
    db.ecrire_preferences(utilisateur["id"], prefs)
    plats, _ = menu.generer(
        {r["id"]: r for r in donnees.recettes_base()}, prefs, donnees.catalogue(), donnees.prix()["chaines"], graine=1
    )
    db.ecrire_menu(utilisateur["id"], db.debut_semaine(), plats)
    at = ouvrir(page, utilisateur)
    assert not at.exception, [e.value for e in at.exception]


def test_bandeau_prix_fictifs_une_fois_et_masquable(utilisateur):
    at = AppTest.from_file(str(RACINE / "app.py"), default_timeout=30)
    at.session_state["email_demo"] = utilisateur["email"]
    at.run()
    assert sum("Prix fictifs</b>" in m.value for m in at.markdown) == 1
    at.button(key="masquer_bandeau").click().run()
    assert not any("Prix fictifs</b>" in m.value for m in at.markdown)


def test_badges_ont_une_definition():
    from components import badges

    h = badges.chips({"cacherout": "halavi", "vegetarien": False, "sans_gluten": False})
    assert "Halavi = à base de lait" in h
    assert "ni lait ni viande" in badges.legende() and "à base de viande" in badges.legende()


def test_swipe_complet_et_annuler(utilisateur):
    from core import db

    db.ecrire_preferences(utilisateur["id"], {**db.PREFS_DEFAUT, "onboarding_fait": True})
    at = ouvrir("decouvrir.py", utilisateur)
    assert not at.exception, [e.value for e in at.exception]
    at.button[1].click().run()  # « J'aime »
    assert [i["action"] for i in db.interactions(utilisateur["id"])] == ["like"]
    annuler = next(b for b in at.button if b.label == "Annuler")
    annuler.click().run()
    assert db.interactions(utilisateur["id"]) == []


def test_onboarding_enregistre_les_regles(utilisateur):
    at = ouvrir("onboarding.py", utilisateur)
    assert not at.exception, [e.value for e in at.exception]
    for _ in range(3):
        next(b for b in at.button if b.label == "Suivant").click().run()
    next(b for b in at.button if b.label == "Terminer").click().run()
    from core import db

    assert db.lire_preferences(utilisateur["id"])["onboarding_fait"] is True
