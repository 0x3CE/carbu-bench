"""Accise (TICPE) et TVA sur les carburants, France métropolitaine.

Tables : data/fiscalite/accise.csv et data/fiscalite/tva.csv. Chaque ligne
vaut de sa date d'effet jusqu'à la ligne suivante du même carburant. Le statut
dit d'où vient le chiffre : officielle (IPP, avec référence légale),
secondaire (Wikipédia, sites spécialisés), deduit (déduction de Claude),
a_verifier.

Accise effective = tarif national + majoration régionale maximale : on suppose
que toutes les régions appliquent le maximum, ce qui était presque le cas. La
surmajoration d'Île-de-France est ignorée.

Prix HT = TTC / (1 + TVA) − accise, la TVA s'appliquant aussi à l'accise.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parents[1]
ACCISE = RACINE / "data" / "fiscalite" / "accise.csv"
TVA = RACINE / "data" / "fiscalite" / "tva.csv"
STATUTS = {"officielle", "secondaire", "deduit", "a_verifier"}
CARBURANTS = {"gazole", "sp95", "e10"}


def lire_accise(chemin: str | Path = ACCISE) -> pd.DataFrame:
    df = pd.read_csv(chemin, parse_dates=["date_effet"])
    attendues = ["date_effet", "carburant", "taux_national_eur_hl",
                 "majoration_regionale_max_eur_hl", "statut", "source"]
    if list(df.columns) != attendues:
        raise ValueError(f"colonnes {list(df.columns)}, attendu {attendues}")
    if not set(df["statut"]) <= STATUTS:
        raise ValueError(f"statuts inconnus : {set(df['statut']) - STATUTS}")
    if not set(df["carburant"]) <= CARBURANTS:
        raise ValueError(f"carburants inconnus : {set(df['carburant']) - CARBURANTS}")
    for carb, g in df.groupby("carburant"):
        if not g["date_effet"].is_monotonic_increasing or g["date_effet"].duplicated().any():
            raise ValueError(f"{carb} : dates d'effet non triées ou en double")
    if (df["taux_national_eur_hl"] <= 0).any() or (df["majoration_regionale_max_eur_hl"] < 0).any():
        raise ValueError("taux négatif ou nul")
    return df


def lire_tva(chemin: str | Path = TVA) -> pd.DataFrame:
    df = pd.read_csv(chemin, parse_dates=["date_effet"])
    if not df["date_effet"].is_monotonic_increasing or not df["taux"].between(0, 1).all():
        raise ValueError("table de TVA incohérente")
    return df


def _en_vigueur(dates: pd.DatetimeIndex, table: pd.DataFrame, valeur: str) -> pd.Series:
    """Valeur en vigueur à chaque date (NaN avant la première date d'effet)."""
    t = table.sort_values("date_effet")
    pos = t["date_effet"].searchsorted(dates, side="right") - 1
    vals = t[valeur].to_numpy(dtype=float)
    out = pd.Series(float("nan"), index=dates)
    ok = pos >= 0
    out[ok] = vals[pos[ok]]
    return out


def accise_effective(dates: pd.DatetimeIndex, carburant: str, accise: pd.DataFrame | None = None) -> pd.Series:
    """Accise effective en €/L à chaque date."""
    accise = lire_accise() if accise is None else accise
    t = accise[accise["carburant"] == carburant].assign(
        total=lambda d: d["taux_national_eur_hl"] + d["majoration_regionale_max_eur_hl"])
    if t.empty:
        raise ValueError(f"pas d'accise pour {carburant!r}")
    return _en_vigueur(pd.DatetimeIndex(dates), t, "total") / 100


def taux_tva(dates: pd.DatetimeIndex, tva: pd.DataFrame | None = None) -> pd.Series:
    return _en_vigueur(pd.DatetimeIndex(dates), lire_tva() if tva is None else tva, "taux")


def prix_ht(serie_ttc: pd.DataFrame, accise: pd.DataFrame | None = None,
            tva: pd.DataFrame | None = None) -> pd.DataFrame:
    """Prix HT (€/L) des carburants de la série TTC qui ont une accise connue."""
    accise = lire_accise() if accise is None else accise
    t = taux_tva(serie_ttc.index, tva)
    colonnes = [c for c in serie_ttc.columns if c in set(accise["carburant"])]
    return pd.DataFrame({c: serie_ttc[c] / (1 + t) - accise_effective(serie_ttc.index, c, accise)
                         for c in colonnes}, index=serie_ttc.index)
