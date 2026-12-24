import numpy as np
import pandas as pd
import pytest

from carbu.boosting import Boosting
from carbu.melange import MELANGES, chances, poids_optimises


def experts(n=1200):
    alea = np.random.default_rng(3)
    y = pd.Series(alea.normal(0, 2, n), pd.date_range("2015-01-01", periods=n))
    return pd.DataFrame({"naif": 0.0, "bon": y + alea.normal(0, .5, n), "mauvais": alea.normal(0, 3, n)}, y.index), y


def test_boosting_apprend_une_interaction_et_ignore_le_bruit():
    alea = np.random.default_rng(0)
    x = alea.normal(size=(3000, 4))
    vrai = np.where(x[:, 0] > 0, 1.0, -1.0) * (x[:, 1] > 0)
    m = Boosting().apprendre(x[:2000], vrai[:2000] + alea.normal(0, .3, 2000))
    assert np.abs(m.prevoir(x[2000:]) - vrai[2000:]).mean() < .15
    bruit = Boosting().apprendre(x[:2000], alea.normal(size=2000)).prevoir(x[2000:])
    assert np.abs(bruit).mean() < .15


def test_poids_optimises_choisissent_le_bon_expert():
    x, y = experts()
    w = poids_optimises(x, y, 7)
    assert np.allclose(w.sum(axis=1), 1) and w.min().min() >= 0
    assert w["bon"].iloc[-1] > .85


@pytest.mark.parametrize("nom", [*MELANGES, "chances"])
def test_aucune_fuite_du_futur(nom):
    x, y = experts()
    f = (lambda x, y: chances(x["bon"], y, 7)) if nom == "chances" else (lambda x, y: MELANGES[nom](x, y, 7).to_frame())
    j, z = 900, y.copy()
    z.iloc[j - 7:] = 40.0  # cibles inconnues la veille de j
    pd.testing.assert_frame_equal(f(x, y).iloc[:j + 1], f(x, z).iloc[:j + 1])
    if nom not in ("moyenne", "médiane"):
        assert not f(x, y).iloc[j + 1:].equals(f(x, z).iloc[j + 1:])


def test_chances_plus_larges_quand_le_marche_s_agite():
    x, y = experts()
    y.iloc[1000:] = x["bon"].iloc[1000:] + 6 * (y - x["bon"]).iloc[1000:]
    q = chances(x["bon"], y, 7)
    largeur = q.q90_c - q.q10_c
    assert largeur.iloc[1100:].mean() > 3 * largeur.iloc[800:1000].mean()
