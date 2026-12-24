"""Tests du modèle ECM : pas de fuite du futur, et il apprend une relation connue."""
import numpy as np
import pandas as pd
import pytest

from carbu.evaluation import diebold_mariano, evaluer, p_student
from carbu.modele_ecm import Reglage, prevoir, remise_ttc

JOURS = pd.date_range("2018-06-01", "2021-05-31")
R = Reglage(fenetre=500, pas=7)


@pytest.fixture(scope="module")
def donnees():
    alea = np.random.default_rng(0)
    gros = pd.Series(45 + np.cumsum(alea.normal(0, 0.6, len(JOURS))), index=JOURS)
    ht = np.empty(len(JOURS))
    ht[0] = 55
    for i in range(1, len(JOURS)):  # la pompe rattrape 10 % de l'écart chaque jour
        ht[i] = ht[i - 1] + 0.10 * (gros.iloc[i - 1] + 10 - ht[i - 1])
    ttc = pd.Series((ht + 60.75) * 1.2 / 100, index=JOURS)
    return ttc, gros[gros.index.dayofweek < 5]


@pytest.mark.parametrize("variante", ["complet", "symetrique", "sans_gros"])
def test_aucune_fuite_du_futur(donnees, variante):
    ttc, gros = donnees
    r = Reglage(fenetre=500, variante=variante)
    ref = prevoir(ttc, gros, "gazole", r, [1, 7], "2020-06-01")
    j = pd.Timestamp("2020-12-09")
    ttc2, gros2 = ttc.copy(), gros.copy()
    ttc2[ttc2.index >= j] += 0.5                          # la pompe à partir de J
    gros2[gros2.index > j - pd.Timedelta(days=3)] += 50   # le gros après J−3
    alt = prevoir(ttc2, gros2, "gazole", r, [1, 7], "2020-06-01")
    a, b = ref[ref.origine <= j], alt[alt.origine <= j]
    assert len(a) > 300
    np.testing.assert_allclose(a.variation_predite_c, b.variation_predite_c)
    # le test a du mordant : le lendemain, la prévision change
    k = j + pd.Timedelta(days=1)
    assert not np.allclose(ref[ref.origine == k].variation_predite_c,
                           alt[alt.origine == k].variation_predite_c)


def test_apprend_une_relation_connue(donnees):
    ttc, gros = donnees
    e = evaluer(ttc.to_frame("gazole"), prevoir(ttc, gros, "gazole", R, [7], "2020-06-01"))
    assert e.abs_c.mean() < 0.7 * e.variation_realisee_c.abs().mean()


def test_remise():
    d = pd.DatetimeIndex(["2022-03-31", "2022-04-01", "2022-09-01", "2022-12-31", "2023-01-01"])
    assert list(remise_ttc(d)) == [0, 18, 30, 10, 0]


def test_diebold_mariano():
    alea = np.random.default_rng(1)
    a = np.abs(alea.normal(0, 1, 500))
    assert diebold_mariano(a, a + 0.5 + alea.normal(0, .1, 500), 7)["p"] < 1e-6
    assert diebold_mariano(a, a + 0.5 + alea.normal(0, .1, 500), 7)["stat"] < 0
    # deux pertes de même loi : environ 5 % de fausses alertes au seuil de 5 %
    alertes = [diebold_mariano(*np.abs(alea.normal(0, 1, (2, 300))), 7)["p"] < 0.05 for _ in range(1000)]
    assert 0.03 < np.mean(alertes) < 0.09


@pytest.mark.parametrize("stat,ddl,p", [(2.228, 10, 0.05), (2.045, 29, 0.05), (2.576, 100000, 0.01), (0, 5, 1)])
def test_loi_de_student(stat, ddl, p):  # valeurs des tables usuelles
    assert p_student(stat, ddl) == pytest.approx(p, abs=2e-4)
