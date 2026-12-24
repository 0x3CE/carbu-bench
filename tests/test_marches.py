"""Tests de carbu/marches.py : lecture et conversion en c€/L."""
import io

import pandas as pd
import pytest

from carbu.marches import LITRES_PAR_BARIL, LITRES_PAR_GALLON, cotations_c_l, lire_bce, lire_fred


def test_conversion():
    fred = lire_fred(io.StringIO("observation_date,DCOILBRENTEU,DDFUELNYH,DGASNYH\n"
                                 "2026-12-21,92,3.3,\n2026-12-22,93,3.4,2.3\n2026-12-23,94,3.5,2.4\n"))
    bce = lire_bce(io.StringIO("KEY,TIME_PERIOD,OBS_VALUE\nEXR.D.USD.EUR.SP00.A,2026-12-21,1.07\n"
                               "EXR.D.USD.EUR.SP00.A,2026-12-22,1.10\nEXR.D.USD.EUR.SP00.A,2026-12-23,\n"))
    c = cotations_c_l(fred, bce)
    assert list(c.index) == list(pd.DatetimeIndex(["2026-12-21", "2026-12-22"]))  # pas de taux le 23
    assert c.loc["2026-12-22", "brent"] == pytest.approx(93 / 1.10 / LITRES_PAR_BARIL * 100)
    assert c.loc["2026-12-22", "gazole_nyh"] == pytest.approx(3.4 / 1.10 / LITRES_PAR_GALLON * 100)
    assert pd.isna(c.loc["2026-12-21", "essence_nyh"])


def test_formats_refuses():
    with pytest.raises(ValueError, match="colonnes"):
        lire_fred(io.StringIO("date,brent\n2026-01-01,90\n"))
    with pytest.raises(ValueError, match="inattendue"):
        lire_bce(io.StringIO("KEY,TIME_PERIOD,OBS_VALUE\nEXR.D.GBP.EUR.SP00.A,2026-01-01,0.8\n"))
