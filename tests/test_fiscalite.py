"""Tests de carbu/fiscalite.py : calcul HT et cohérence des tables committées."""
import io

import pandas as pd
import pytest

from carbu.fiscalite import accise_effective, lire_accise, lire_tva, prix_ht, taux_tva

ENTETE = "date_effet,carburant,taux_national_eur_hl,majoration_regionale_max_eur_hl,statut,source\n"


def accise_test(lignes):
    return lire_accise(io.StringIO(ENTETE + lignes))


def test_en_vigueur_jusqu_au_changement():
    a = accise_test("2020-01-01,gazole,50,1,officielle,x\n2020-06-01,gazole,60,0,officielle,x\n")
    d = pd.DatetimeIndex(["2019-12-31", "2020-01-01", "2020-05-31", "2020-06-01"])
    s = accise_effective(d, "gazole", a)
    assert s.isna().iloc[0]
    assert list(s.iloc[1:].round(4)) == [0.51, 0.51, 0.60]


def test_prix_ht():
    a = accise_test("2020-01-01,gazole,50,1,officielle,x\n")
    tva = lire_tva(io.StringIO("date_effet,taux,statut,source\n2014-01-01,0.2,officielle,x\n"))
    ttc = pd.DataFrame({"gazole": [1.812], "e85": [0.9]}, index=pd.DatetimeIndex(["2020-03-01"]))
    ht = prix_ht(ttc, a, tva)
    assert list(ht.columns) == ["gazole"]  # pas d'accise connue pour l'E85
    assert ht.iloc[0, 0] == pytest.approx(1.812 / 1.2 - 0.51)


@pytest.mark.parametrize("lignes,message", [
    ("2020-06-01,gazole,50,0,officielle,x\n2020-01-01,gazole,60,0,officielle,x\n", "triées"),
    ("2020-01-01,gazole,50,0,inventé,x\n", "statuts"),
    ("2020-01-01,diesel,50,0,officielle,x\n", "carburants"),
    ("2020-01-01,gazole,-1,0,officielle,x\n", "taux"),
])
def test_table_incoherente(lignes, message):
    with pytest.raises(ValueError, match=message):
        accise_test(lignes)


def test_tables_du_depot():
    a = lire_accise()
    d = pd.DatetimeIndex(["2009-04-01", "2018-06-01", "2024-06-01", "2026-06-01"])
    for carb in ["gazole", "sp95", "e10"]:
        assert not accise_effective(d, carb, a).isna().any(), carb
    # Valeurs officielles (IPP) : tarif national + majoration régionale maximale
    assert accise_effective(pd.DatetimeIndex(["2024-06-01"]), "gazole", a).iloc[0] == pytest.approx(0.6075)
    assert accise_effective(pd.DatetimeIndex(["2026-06-01"]), "sp95", a).iloc[0] == pytest.approx(0.6902)
    # 2025-08-01 : majoration intégrée au tarif national, accise effective inchangée
    avant_apres = accise_effective(pd.DatetimeIndex(["2025-07-31", "2025-08-01"]), "e10", a)
    assert avant_apres.iloc[0] == pytest.approx(avant_apres.iloc[1])
    t = taux_tva(pd.DatetimeIndex(["2013-12-31", "2014-01-01"]))
    assert list(t) == [0.196, 0.2]
