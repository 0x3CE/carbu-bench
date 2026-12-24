"""Tests de carbu/evaluation.py sur une série dont les erreurs se calculent à la main."""
import pandas as pd
import pytest

from carbu.evaluation import evaluer, previsions_naives, resumer


@pytest.fixture
def serie():
    # gazole : 2,00 puis +1 c par jour ; e10 : constant, avec un jour manquant
    jours = pd.date_range("2026-01-01", periods=5)
    s = pd.DataFrame({"gazole": [2.00, 2.01, 2.02, 2.03, 2.04],
                      "e10": [1.90, 1.90, None, 1.90, 1.90]}, index=jours)
    return s


def test_naif_erreur_egale_variation(serie):
    e = evaluer(serie, previsions_naives(serie, horizons=[1, 3]))
    g = e[e.carburant == "gazole"].set_index(["origine", "horizon"])
    assert g.loc[(pd.Timestamp("2026-01-01"), 1), "erreur_c"] == pytest.approx(1.0)
    assert g.loc[(pd.Timestamp("2026-01-01"), 3), "erreur_c"] == pytest.approx(3.0)
    assert g.loc[(pd.Timestamp("2026-01-01"), 3), "abs_pct"] == pytest.approx(3 / 203 * 100)
    # 4 origines évaluables à h=1, 2 à h=3 (la cible doit exister)
    assert (g.reset_index().groupby("horizon").size() == pd.Series({1: 4, 3: 2})).all()


def test_jour_manquant_ni_origine_ni_cible(serie):
    e = evaluer(serie, previsions_naives(serie, horizons=[1]))
    e10 = e[e.carburant == "e10"]
    assert pd.Timestamp("2026-01-03") not in set(e10.origine) | set(e10.cible)
    assert len(e10) == 2  # 01→02 et 04→05
    assert e10.abs_c.eq(0).all()


def test_prevision_non_nulle(serie):
    p = pd.DataFrame({"carburant": ["gazole"], "origine": ["2026-01-01"], "horizon": [2],
                      "variation_predite_c": [2.5]})
    e = evaluer(serie, p)
    assert e.loc[0, "erreur_c"] == pytest.approx(-0.5)
    assert e.loc[0, "cible"] == pd.Timestamp("2026-01-03")


def test_doublon_refuse(serie):
    p = previsions_naives(serie, horizons=[1])
    with pytest.raises(ValueError, match="plusieurs"):
        evaluer(serie, pd.concat([p, p.head(1)]))


def test_resumer(serie):
    r = resumer(evaluer(serie, previsions_naives(serie, horizons=[1])), ["carburant", "horizon"])
    r = r.set_index("carburant")
    assert r.loc["gazole", "mae_c"] == pytest.approx(1.0)
    assert r.loc["gazole", "n"] == 4
    assert r.loc["e10", "mae_c"] == 0
