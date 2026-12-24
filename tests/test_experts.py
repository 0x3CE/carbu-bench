"""Le mélange publié : calcul réel sur des données fabriquées, à J+7."""
import numpy as np
import pandas as pd

import carbu  # noqa: F401
from carbu import experts

J = pd.Timestamp("2025-06-10")


def fabriquer():
    jours = pd.date_range(J - pd.Timedelta(days=experts.HISTORIQUE), J + pd.Timedelta(days=9))
    alea = np.random.default_rng(0)
    g = 60 + alea.normal(0, .5, (len(jours), 3)).cumsum(axis=0)
    gros = pd.DataFrame(g, jours, ["brent", "gazole_nyh", "essence_nyh"])
    pompe = gros[["gazole_nyh", "essence_nyh"]].shift(3).ewm(halflife=6).mean().bfill() * 1.2 + 90
    return (pompe / 100).set_axis(["gazole", "e10"], axis=1), gros[gros.index.dayofweek < 5]


def test_melange_du_jour_ignore_le_futur_et_suit_le_gros():
    prix, gros = fabriquer()
    prix.loc[J:] = np.nan
    a = experts.prevoir_jour(prix[:J], gros[:J - pd.Timedelta(days=3)], J, 7)
    # prix du jour J et cotations trop récentes : présents par erreur, ils ne doivent rien changer
    faux_prix, faux_gros = prix[:J].copy(), gros[:J].copy()
    faux_prix.loc[J] = 9.0
    faux_gros[faux_gros.index > J - pd.Timedelta(days=3)] += 50
    b = experts.prevoir_jour(faux_prix, faux_gros, J, 7)
    for c in ("gazole", "e10"):
        assert a[c] == b[c]
        assert abs(a[c]["p_baisse"] + a[c]["p_stable"] + a[c]["p_hausse"] - 1) < 1e-9
        assert a[c]["q10_c"] < a[c]["variation_predite_c"] < a[c]["q90_c"]
