import numpy as np
import pandas as pd
import pytest

from carbu.probabilites import ajouter_probabilites, rps
from carbu.prudence import melanger_chances, reduire_amplitude


def fabriquer(n=1500, exces=2.0):
    """Le modèle annonce `exces` fois la vraie tendance."""
    alea = np.random.default_rng(1)
    vrai = alea.normal(0, 2, n)
    y, p = vrai + alea.normal(0, 1, n), exces * vrai
    return pd.DataFrame({"carburant": "gazole", "origine": pd.date_range("2015-01-01", periods=n), "horizon": 7,
                         "variation_predite_c": p, "variation_realisee_c": y, "erreur_c": y - p, "abs_c": abs(y - p)})


def test_facteur_retrouve_l_exces():
    r = reduire_amplitude(fabriquer(), 365)
    assert r.facteur.iloc[:187].eq(1).all()  # pas assez de recul : aucune correction
    assert r.facteur.iloc[400:].mean() == pytest.approx(0.5, abs=0.03)
    assert r.abs_c.iloc[400:].mean() < 0.6 * fabriquer().abs_c.iloc[400:].mean()


def test_modele_juste_reste_presque_intact():
    assert reduire_amplitude(fabriquer(exces=1.0), 730).facteur.iloc[400:].mean() > 0.95


def test_melange_ameliore_et_reste_une_distribution():
    e = ajouter_probabilites(fabriquer(), 180)
    m = melanger_chances(e, 365, 180)
    s = slice(600, None)
    assert rps(m)[s].mean() < rps(e)[s].mean()
    assert np.allclose(m[["p_baisse", "p_stable", "p_hausse"]].sum(axis=1)[s], 1)


@pytest.mark.parametrize("corriger", [lambda e: reduire_amplitude(e, 365).facteur,
                                      lambda e: melanger_chances(ajouter_probabilites(e, 180), 365, 180).poids])
def test_aucune_fuite_du_futur(corriger):
    e = fabriquer()
    j = 900
    f = e.copy()
    f.loc[j - 7:, "variation_realisee_c"] = 50.0  # cibles inconnues la veille de l'origine j
    f["erreur_c"] = f.variation_realisee_c - f.variation_predite_c
    assert corriger(e)[:j + 1].equals(corriger(f)[:j + 1])
    assert not corriger(e)[j + 1:].equals(corriger(f)[j + 1:])
