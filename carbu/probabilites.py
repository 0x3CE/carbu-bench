"""Probabilités de baisse, de stabilité et de hausse, tirées des erreurs passées du modèle.

Pour une prévision faite à l'origine J, les issues possibles sont la prévision
plus chacune des erreurs du même modèle sur les `fenetre` dernières origines
dont la cible était connue la veille de J.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SEUIL_C = 1.0  # en deçà de ±1 c/L, le prix est dit stable
COLONNES = ["p_baisse", "p_stable", "p_hausse", "q10_c", "q90_c"]


def distribution(prevision: float, erreurs: np.ndarray) -> dict:
    """Probabilités (jamais 0 ni 1) et intervalle à 80 % pour une prévision."""
    issues = prevision + np.asarray(erreurs, dtype=float)
    n = np.array([(issues <= -SEUIL_C).sum(), (np.abs(issues) < SEUIL_C).sum(), (issues >= SEUIL_C).sum()])
    p = (n + 0.5) / (n.sum() + 1.5)
    q10, q90 = np.quantile(issues, [0.1, 0.9])
    return dict(zip(COLONNES, [*p, q10, q90]))


def ajouter_probabilites(e: pd.DataFrame, fenetre: int) -> pd.DataFrame:
    """Ajoute COLONNES à des prévisions évaluées (un carburant, un horizon, une ligne par jour)."""
    e = e.sort_values("origine").reset_index(drop=True)
    if e["horizon"].nunique() != 1 or not (e["origine"].diff().dropna() == pd.Timedelta(days=1)).all():
        raise ValueError("il faut un seul horizon et une ligne par jour, sans trou")
    h, err = int(e["horizon"].iloc[0]), e["erreur_c"].to_numpy()
    lignes = [distribution(p, err[i - h - fenetre:i - h]) if i >= h + fenetre else {}
              for i, p in enumerate(e["variation_predite_c"])]
    return e.join(pd.DataFrame(lignes, columns=COLONNES))


def rps(e: pd.DataFrame) -> pd.Series:
    """Ranked probability score par prévision (0 = parfait)."""
    baisse = (e["variation_realisee_c"] <= -SEUIL_C).astype(float)
    hausse = (e["variation_realisee_c"] >= SEUIL_C).astype(float)
    return ((e["p_baisse"] - baisse) ** 2 + (e["p_hausse"] - hausse) ** 2) / 2
