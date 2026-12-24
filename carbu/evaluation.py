"""Évaluation des prévisions de variation (règles du duel, voir CLAUDE.md).

Convention, commune à tous les modèles :
- une prévision faite le jour J (l'« origine ») pour l'horizon h porte sur la
  **variation** P(J+h) − P(J), en centimes par litre, P étant le prix moyen
  du jour (règle « moyenne », voir JOURNAL.md) ;
- le naïf prévoit une variation nulle ;
- l'information utilisable à l'origine J s'arrête à J−1 (prévision publiée
  avant 05:00 UTC). Ce module ne le vérifie pas : c'est au modèle de ne pas
  regarder P(J) ni après. Le naïf, lui, n'utilise aucune donnée ;
- l'erreur est réalisé − prévu, en c/L. L'erreur en % rapporte |erreur| au
  prix réalisé P(J+h) ;
- les dates sont calendaires : pas de remplissage, une cible sans prix est
  écartée.
"""
from __future__ import annotations

from collections.abc import Iterable

import pandas as pd

COLONNES_PREVISION = ["carburant", "origine", "horizon", "variation_predite_c"]


def previsions_naives(serie: pd.DataFrame, horizons: Iterable[int] = range(1, 8)) -> pd.DataFrame:
    """Variation nulle pour chaque jour, carburant et horizon de la série."""
    longue = serie.stack().rename("prix").reset_index()
    longue.columns = ["origine", "carburant", "prix"]
    morceaux = [longue.assign(horizon=h) for h in horizons]
    p = pd.concat(morceaux, ignore_index=True)
    p["variation_predite_c"] = 0.0
    return p[COLONNES_PREVISION]


def evaluer(serie: pd.DataFrame, previsions: pd.DataFrame) -> pd.DataFrame:
    """Joint chaque prévision à la variation réalisée.

    serie : index date (jour), une colonne par carburant, prix en €/L.
    previsions : colonnes COLONNES_PREVISION.
    Renvoie une ligne par prévision évaluable, avec cible, prix d'origine et
    de cible (c/L), variation réalisée, erreur, erreur absolue et en %.
    """
    manquantes = set(COLONNES_PREVISION) - set(previsions.columns)
    if manquantes:
        raise ValueError(f"colonnes manquantes : {sorted(manquantes)}")
    if previsions.duplicated(["carburant", "origine", "horizon"]).any():
        raise ValueError("plusieurs prévisions pour un même (carburant, origine, horizon)")

    prix = (serie * 100).stack().rename("prix_c")
    prix.index.names = ["date", "carburant"]

    e = previsions.copy()
    e["origine"] = pd.to_datetime(e["origine"])
    e["cible"] = e["origine"] + pd.to_timedelta(e["horizon"], unit="D")
    e = e.join(prix.rename("prix_origine_c"), on=["origine", "carburant"])
    e = e.join(prix.rename("prix_cible_c"), on=["cible", "carburant"])
    e = e.dropna(subset=["prix_origine_c", "prix_cible_c"]).reset_index(drop=True)

    e["variation_realisee_c"] = e["prix_cible_c"] - e["prix_origine_c"]
    e["erreur_c"] = e["variation_realisee_c"] - e["variation_predite_c"]
    e["abs_c"] = e["erreur_c"].abs()
    e["abs_pct"] = e["abs_c"] / e["prix_cible_c"] * 100
    return e


def resumer(erreurs: pd.DataFrame, par: list[str]) -> pd.DataFrame:
    """MAE (c/L), erreur moyenne en % et nombre de prévisions, par groupe."""
    return (erreurs.groupby(par)
                   .agg(mae_c=("abs_c", "mean"), mape_pct=("abs_pct", "mean"), n=("abs_c", "size"))
                   .reset_index())
