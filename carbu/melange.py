"""Mélange de plusieurs prévisions, et chances adaptées à l'agitation du marché.

Tableaux indexés par origine, une ligne par jour sans trou. Au jour i, seules les
lignes jusqu'à i−h−1 ont une cible connue : c'est tout ce que ces fonctions utilisent.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from carbu.probabilites import COLONNES, distribution

FENETRE_POIDS = 730


def _connu(e: pd.DataFrame, h: int) -> pd.DataFrame:
    if not (e.index.to_series().diff().dropna() == pd.Timedelta(days=1)).all():
        raise ValueError("il faut une ligne par jour, sans trou")
    return e.shift(h + 1)


def moyenne(x, y, h):
    return x.drop(columns="naif").mean(axis=1)


def mediane(x, y, h):
    return x.drop(columns="naif").median(axis=1)


def erreur_recente(x, y, h, jours=180, puissance=4):
    """Poids en 1 / MAE^puissance sur les `jours` dernières erreurs connues."""
    mae = _connu(x.sub(y, axis=0).abs(), h).rolling(jours, min_periods=60).mean()
    p = mae.pow(-puissance)
    return (x * p.div(p.sum(axis=1), axis=0)).sum(axis=1, min_count=1)


def poids_optimises(x, y, h, pas=7, tours=300) -> pd.DataFrame:
    """Poids positifs de somme 1 qui minimisent l'erreur absolue passée. Le naïf en fait partie : il sert de frein."""
    xv, yv, n, k = x.to_numpy(), y.to_numpy(), len(x), x.shape[1]
    poids = np.full((n, k), np.nan)
    for j0 in range(0, n, pas):
        fin = j0 - h
        t = np.arange(max(0, fin - FENETRE_POIDS), max(0, fin))
        t = t[np.isfinite(yv[t]) & np.isfinite(xv[t]).all(axis=1)]
        w = np.full(k, 1 / k)
        if len(t) >= 180:
            a, b = xv[t], yv[t]
            echelle, cumul = np.abs(a - b[:, None]).mean(), np.zeros(k)
            for i in range(1, tours + 1):  # gradient exponentiel, moyenne des poids
                g = -a.T @ np.sign(b - a @ w) / len(t) / echelle
                w = w * np.exp(-2 / np.sqrt(i) * (g - g.min()))
                w /= w.sum()
                cumul += w
            w = cumul / tours
        poids[j0:j0 + pas] = w
    return pd.DataFrame(poids, index=x.index, columns=x.columns)


def optimise(x, y, h):
    return (x * poids_optimises(x, y, h)).sum(axis=1, skipna=False)


MELANGES = {"moyenne": moyenne, "médiane": mediane, "erreur récente": erreur_recente, "poids optimisés": optimise}


def echelle(prevision: pd.Series, y: pd.Series, h: int, demi_vie: int, ampleur: float) -> pd.Series:
    """Erreur attendue : erreurs récentes connues, plus une part de l'ampleur prévue."""
    recente = _connu((y - prevision).abs().to_frame(), h).iloc[:, 0].ewm(halflife=demi_vie, min_periods=30).mean()
    return (recente + ampleur * prevision.abs()).clip(lower=0.1)


def chances(prevision: pd.Series, y: pd.Series, h: int, fenetre=730, demi_vie=30, ampleur=0.25) -> pd.DataFrame:
    """Probabilités et intervalle : erreurs passées remises à l'échelle d'aujourd'hui."""
    s = echelle(prevision, y, h, demi_vie, ampleur)
    z, p, sv = ((y - prevision) / s).to_numpy(), prevision.to_numpy(), s.to_numpy()
    lignes = []
    for i in range(len(p)):
        passe = z[max(0, i - h - fenetre):max(0, i - h)]
        passe = passe[np.isfinite(passe)]
        lignes.append(distribution(p[i], passe * sv[i]) if len(passe) >= 180 and np.isfinite(p[i] * sv[i]) else {})
    return pd.DataFrame(lignes, columns=COLONNES, index=prevision.index)
