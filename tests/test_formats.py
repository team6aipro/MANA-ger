from datetime import date

from services import formats as f

NBSP = "\u00a0"


def test_date_longue_en_francais():
    assert f.date_longue("2026-12-20") == "dimanche 20 décembre"
    assert f.date_longue(date(2026, 11, 1)) == "dimanche 1er novembre"
    assert f.date_longue("2026-08-05", annee=True) == "mercredi 5 août 2026"
    assert f.semaine_du("2026-12-20") == "Semaine du dimanche 20 décembre"
    assert f.date_courte("2027-02-03") == "3 février"


def test_tous_les_jours_et_mois_sont_couverts():
    for m in range(1, 13):
        assert f.date_longue(date(2026, m, 15)).split()[-1] == f.MOIS[m - 1]
    assert {f.date_longue(date(2026, 12, d)).split()[0] for d in range(7, 14)} == set(f.JOURS)


def test_prix_virgule_et_espace_insecable():
    assert f.prix(138.04) == f"138,04{NBSP}₪"
    assert f.prix(5) == f"5,00{NBSP}₪"
    assert f.prix(1234.5) == f"1{NBSP}234,50{NBSP}₪"
    assert " " not in f.prix(1234.5)  # aucune espace normale
    assert f.prix_arrondi(138.04) == f"138{NBSP}₪"
    assert f.approx(38.4) == f"≈{NBSP}38{NBSP}₪"
