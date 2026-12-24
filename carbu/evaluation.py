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
from math import atan, exp, lgamma, pi, sqrt

import numpy as np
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


def p_student(stat: float, ddl: int) -> float:
    """P(|T| > |stat|) pour une loi de Student (intégration après T = √ddl·tan θ, sans SciPy)."""
    theta = np.linspace(atan(abs(stat) / sqrt(ddl)), pi / 2, 20001)
    f = np.cos(theta) ** (ddl - 1)
    aire = float((f[1:] + f[:-1]).sum() / 2 * (theta[1] - theta[0]))
    return min(1.0, 2 * aire * exp(lgamma((ddl + 1) / 2) - lgamma(ddl / 2)) / sqrt(pi))


def diebold_mariano(perte_a: pd.Series, perte_b: pd.Series, h: int) -> dict:
    """Test de Diebold-Mariano (bilatéral), correction de Harvey-Leybourne-Newbold.

    Pertes dans l'ordre chronologique, une par origine. Variance HAC à h−1 retards
    (poids de Bartlett). Statistique négative : A fait mieux que B.
    """
    d = np.asarray(perte_a, dtype=float) - np.asarray(perte_b, dtype=float)
    n = len(d)
    if n <= 2 * h:
        raise ValueError("trop peu de prévisions")
    c = d - d.mean()
    variance = c @ c / n + 2 * sum((1 - k / h) * (c[k:] @ c[:-k]) / n for k in range(1, h))
    if variance <= 0:
        return {"stat": float("nan"), "p": float("nan"), "n": n}
    stat = d.mean() / np.sqrt(variance / n) * np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
    return {"stat": float(stat), "p": p_student(stat, n - 1), "n": n}
