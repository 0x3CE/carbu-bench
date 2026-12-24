"""Chargement des prix moyens quotidiens France (agrégat Chiffrex, Licence Ouverte).

Source : https://www.data.gouv.fr/api/1/datasets/r/024ec307-dd27-44a6-a8ee-d4e10043ffe6
Format : date,carburant,prix_moyen,prix_min,prix_max,nb_stations (prix en €/L TTC).

Particularité constatée le 2026-12-24 : jusqu'au 2026-05-25, une ligne par jour
et par carburant. À partir du 2026-05-26, le fichier empile des instantanés
intrajournaliers (jusqu'à 99 par jour), sans horodatage. Seul leur ordre dans
le fichier les distingue : il est conservé dans la colonne `rang` (0 = premier).

Le choix de l'instantané qui représente un jour est une décision de méthode
(fuite de données, cohérence avec `prix_actuel` de Chiffrex) : il n'y a donc
pas de valeur par défaut, voir `serie_quotidienne`.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

COLONNES = ["date", "carburant", "prix_moyen", "prix_min", "prix_max", "nb_stations"]
CARBURANTS = {"gazole", "sp95", "sp98", "e10", "e85", "gplc"}
REGLES = {"premier", "dernier", "moyenne"}


class FormatInattendu(ValueError):
    """Le fichier ne respecte plus le format attendu."""


def lire_brut(chemin: str | Path) -> pd.DataFrame:
    """Lit et contrôle le fichier, sans rien agréger.

    Ajoute `rang` (ordre de l'instantané dans la journée, d'après l'ordre du
    fichier) et `n_instantanes` (nombre d'instantanés ce jour-là pour ce carburant).
    Lève FormatInattendu au moindre écart, plutôt que de corriger en silence.
    """
    df = pd.read_csv(chemin, dtype={"carburant": "string"})

    if list(df.columns) != COLONNES:
        raise FormatInattendu(f"colonnes {list(df.columns)}, attendu {COLONNES}")
    if df.empty:
        raise FormatInattendu("fichier vide")
    if df.isna().any().any():
        raise FormatInattendu(f"valeurs manquantes : {df.isna().sum()[lambda s: s > 0].to_dict()}")

    try:
        df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d")
    except ValueError as err:
        raise FormatInattendu(f"date illisible : {err}") from err

    inconnus = set(df["carburant"]) - CARBURANTS
    if inconnus:
        raise FormatInattendu(f"carburants inconnus : {sorted(inconnus)}")

    # `rang` n'a de sens que si le fichier est dans l'ordre chronologique.
    if not df["date"].is_monotonic_increasing:
        raise FormatInattendu("dates non triées : l'ordre des instantanés est perdu")

    incoherent = (
        (df["prix_moyen"] <= 0)
        | (df["prix_min"] > df["prix_moyen"])
        | (df["prix_moyen"] > df["prix_max"])
        | (df["nb_stations"] <= 0)
    )
    if incoherent.any():
        raise FormatInattendu(f"{int(incoherent.sum())} lignes incohérentes (min ≤ moyen ≤ max, > 0)")

    cle = ["date", "carburant"]
    df["rang"] = df.groupby(cle).cumcount()
    df["n_instantanes"] = df.groupby(cle)["rang"].transform("size")
    df["carburant"] = df["carburant"].astype(str)
    return df.reset_index(drop=True)


def serie_quotidienne(brut: pd.DataFrame, regle: str) -> pd.DataFrame:
    """Une valeur par jour et par carburant : index date, une colonne par carburant (€/L).

    regle :
      - "premier" : premier instantané du jour ;
      - "dernier" : dernier instantané du jour ;
      - "moyenne" : moyenne des instantanés du jour.
    Les trois coïncident avant le 2026-05-26 (un seul instantané par jour).
    Un carburant absent un jour donné vaut NaN (pas de remplissage).
    """
    if regle not in REGLES:
        raise ValueError(f"regle doit valoir l'un de {sorted(REGLES)}, reçu {regle!r}")
    g = brut.groupby(["date", "carburant"])["prix_moyen"]
    s = {"premier": g.first, "dernier": g.last, "moyenne": g.mean}[regle]()
    large = s.unstack("carburant").sort_index()
    large.columns.name = None
    return large


# --- Instantanés horodatés par scripts/archive_prix_quotidiens.py -----------

def lire_instantanes(chemin: str | Path) -> pd.DataFrame:
    """Lit data/prix_quotidiens/instantanes.csv. `vu_le_utc` est un datetime UTC."""
    df = pd.read_csv(chemin, dtype={"carburant": "string"})
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d")
    df["vu_le_utc"] = pd.to_datetime(df["vu_le_utc"], utc=True)
    df["carburant"] = df["carburant"].astype(str)
    return df


def moyenne_connue(instantanes: pd.DataFrame, connu_avant) -> pd.DataFrame:
    """Moyenne du jour calculée avec les seuls instantanés vus avant `connu_avant`.

    `connu_avant` : instant UTC (str ISO ou datetime avec fuseau), exclu.
    Renvoie date, carburant, prix_moyen, n_instantanes. Un jour dont aucun
    instantané n'était connu n'apparaît pas. `n_instantanes` permet de repérer
    une journée encore incomplète.
    """
    limite = pd.Timestamp(connu_avant)
    if limite.tzinfo is None:
        raise ValueError("connu_avant doit porter un fuseau (UTC)")
    vus = instantanes[instantanes["vu_le_utc"] < limite]
    return (vus.groupby(["date", "carburant"], as_index=False)
               .agg(prix_moyen=("prix_moyen", "mean"), n_instantanes=("prix_moyen", "size")))
