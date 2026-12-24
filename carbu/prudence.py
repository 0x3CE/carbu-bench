"""Corrections de la surconfiance, apprises seulement sur des prévisions dont la cible était connue.

Entrée : prévisions évaluées d'un carburant et d'un horizon, une ligne par jour sans trou.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from carbu.probabilites import COLONNES, SEUIL_C, ajouter_probabilites

MINIMUM = 180  # jours connus avant de corriger quoi que ce soit


def _rapport_glissant(haut: np.ndarray, bas: np.ndarray, h: int, fenetre: int) -> np.ndarray:
    """Somme(haut) / somme(bas) sur la fenêtre connue la veille de chaque origine, bornée à [0, 1]."""
    connu = np.isfinite(haut) & np.isfinite(bas)
    ch, cb, cn = (np.concatenate([[0], np.cumsum(np.where(connu, v, 0.0))]) for v in (haut, bas, np.ones(len(haut))))
    fin = np.maximum(np.arange(len(haut)) - h, 0)  # la cible de l'origine i-h-1 est connue la veille de i
    debut = np.maximum(fin - fenetre, 0)
    b = cb[fin] - cb[debut]
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.clip((ch[fin] - ch[debut]) / b, 0, 1)
    return np.where((cn[fin] - cn[debut] >= MINIMUM) & (b > 0), r, 1.0)


def reduire_amplitude(e: pd.DataFrame, fenetre: int) -> pd.DataFrame:
    """(A) Multiplie la prévision par un facteur appris : 1 = inchangée, 0 = « le prix ne bouge pas »."""
    e = e.sort_values("origine").reset_index(drop=True)
    p, y = e["variation_predite_c"].to_numpy(), e["variation_realisee_c"].to_numpy()
    facteur = _rapport_glissant(p * y, p * p, int(e["horizon"].iloc[0]), fenetre)
    corrige = p * facteur
    return e.assign(facteur=facteur, variation_predite_c=corrige, erreur_c=y - corrige, abs_c=np.abs(y - corrige))


def melanger_chances(e: pd.DataFrame, fenetre: int, fenetre_erreurs: int) -> pd.DataFrame:
    """(B) Ramène les chances vers les fréquences récentes. e doit déjà porter les probabilités."""
    e = e.sort_values("origine").reset_index(drop=True)
    y = e["variation_realisee_c"]
    base = ajouter_probabilites(e.drop(columns=COLONNES).assign(variation_predite_c=0.0, erreur_c=y), fenetre_erreurs)
    haut, bas = np.zeros(len(e)), np.zeros(len(e))
    for col, vrai in (("p_baisse", y <= -SEUIL_C), ("p_hausse", y >= SEUIL_C)):
        ecart = (e[col] - base[col]).to_numpy()
        haut += ecart * (vrai.to_numpy(dtype=float) - base[col].to_numpy())
        bas += ecart ** 2
    poids = _rapport_glissant(haut, bas, int(e["horizon"].iloc[0]), fenetre)
    return e.assign(poids=poids, **{c: poids * e[c] + (1 - poids) * base[c] for c in ("p_baisse", "p_stable", "p_hausse")})
