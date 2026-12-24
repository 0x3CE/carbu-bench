"""Cotations de marché : Brent et produits raffinés (EIA via FRED), EUR/USD (BCE).

Sources :
- FRED (Federal Reserve Bank of St. Louis), séries de l'EIA, domaine public :
  DCOILBRENTEU (Brent, $/baril), DDFUELNYH (gazole port de New York, $/gallon),
  DGASNYH (essence port de New York, $/gallon).
- BCE, taux de référence EUR/USD (dollars pour 1 euro), fixé vers 14:15 CET et
  publié vers 16:00 CET les jours ouvrés TARGET.

Les dates sont des dates de valeur, pas de publication : le délai réel est
mesuré par scripts/archive_marches.py (colonne vu_le_utc).
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

LITRES_PAR_BARIL = 158.987294928
LITRES_PAR_GALLON = 3.785411784
SERIES_FRED = {"DCOILBRENTEU": "brent", "DDFUELNYH": "gazole_nyh", "DGASNYH": "essence_nyh"}
UNITE = {"brent": LITRES_PAR_BARIL, "gazole_nyh": LITRES_PAR_GALLON, "essence_nyh": LITRES_PAR_GALLON}


def lire_fred(chemin: str | Path) -> pd.DataFrame:
    """Index date de valeur ; une colonne par série (brent, gazole_nyh, essence_nyh), en $."""
    df = pd.read_csv(chemin, na_values=["."])
    attendues = ["observation_date", *SERIES_FRED]
    if list(df.columns) != attendues:
        raise ValueError(f"colonnes {list(df.columns)}, attendu {attendues}")
    df["observation_date"] = pd.to_datetime(df["observation_date"], format="%Y-%m-%d")
    df = df.set_index("observation_date").rename(columns=SERIES_FRED)
    df.index.name = "date"
    if not df.index.is_monotonic_increasing or df.index.duplicated().any():
        raise ValueError("dates FRED non triées ou en double")
    if (df <= 0).any().any():
        raise ValueError("cotation négative ou nulle")
    return df


def lire_bce(chemin: str | Path) -> pd.Series:
    """EUR/USD de référence (dollars pour 1 euro), index date de valeur, jours fériés exclus."""
    df = pd.read_csv(chemin, usecols=["KEY", "TIME_PERIOD", "OBS_VALUE"])
    if set(df["KEY"]) != {"EXR.D.USD.EUR.SP00.A"}:
        raise ValueError(f"série BCE inattendue : {set(df['KEY'])}")
    s = (df.dropna(subset=["OBS_VALUE"])
           .assign(date=lambda d: pd.to_datetime(d["TIME_PERIOD"], format="%Y-%m-%d"))
           .set_index("date")["OBS_VALUE"].sort_index().rename("eurusd"))
    if s.index.duplicated().any() or not s.between(0.5, 2.0).all():
        raise ValueError("EUR/USD en double ou hors de [0,5 ; 2]")
    return s


def cotations_c_l(fred: pd.DataFrame, eurusd: pd.Series) -> pd.DataFrame:
    """Cotations en centimes d'euro par litre, aux dates de valeur où les deux existent.

    Le taux du même jour de valeur est utilisé. Un jour sans taux BCE (férié
    TARGET) n'a pas de cotation en euros : pas de remplissage ici.
    """
    joint = fred.join(eurusd, how="inner")
    return pd.DataFrame({c: joint[c] / joint["eurusd"] / UNITE[c] * 100 for c in UNITE},
                        index=joint.index)
