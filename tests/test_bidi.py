from services import bidi, magasins


def test_hebreu_isole_dans_bdi():
    assert bidi.hebreu("חלב") == '<bdi lang="he" dir="rtl">חלב</bdi>'


def test_hebreu_echappe_le_html():
    assert "<script>" not in bidi.hebreu("<script>")


def test_adresse_isole_chaque_partie():
    h = bidi.adresse("שלי ירושלים- ניות", "האומן 15, תלפיות")
    assert h.count("<bdi") == 2 and " · " in h
    assert "האומן 15, תלפיות</bdi>" in h


def test_texte_francais_non_isole():
    assert bidi.isoler("Rue de Paris") == "Rue de Paris"
    assert not bidi.contient_hebreu("abc 123")


def test_texte_brut_avec_isolats():
    assert bidi.isoler_texte("חלב") == "\u2067חלב\u2069"
    assert bidi.isoler_texte("Lait") == "Lait"


def test_libelle_magasin_contient_hebreu_isole():
    m = magasins.tous()[0]
    assert m["adresse"] in magasins.libelle(m)


def test_adresse_magasin_bien_ordonnee():
    m = {"chaine": "rami_levy", "id": "001", "nom": "תלפיות", "adresse": "האומן,15"}
    assert magasins.rue(m) == "האומן 15"
    assert magasins.adresse_complete(m) == "האומן 15, תלפיות"
    assert magasins.adresse_complete({"nom": "x", "adresse": "פייר קניג 26 קניון הדר"}) == "פייר קניג 26 קניון הדר, x"
    assert "האומן 15" in magasins.lien_itineraire({**m}).replace("%20", " ") or "15" in magasins.lien_itineraire(m)
