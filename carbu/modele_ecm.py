"""Modèle à correction d'erreur asymétrique : prix à la pompe contre prix de gros.

Pour chaque horizon h, régression directe de la variation P(J+h) − P(J), en c/L HT, sur :
- l'écart entre la marge de la veille (HT − gros) et son niveau habituel, avec un
  coefficient quand la marge est trop haute et un autre quand elle est trop basse ;
- les variations récentes du gros, hausses et baisses séparées ;
- l'élan récent du prix à la pompe ;
- le jour de la semaine.
Le « niveau habituel » de la marge est sa médiane sur l'année écoulée : elle dérive dans le temps.

Information à l'origine J : pompe jusqu'à J−1, gros jusqu'à la date de valeur J−delai_gros.
Réestimation tous les 7 jours, sur une fenêtre glissante dont toutes les cibles sont connues.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from carbu.fiscalite import accise_effective, taux_tva

EVENEMENTS = Path(__file__).resolve().parents[1] / "data" / "evenements.csv"
PRODUIT = {"gazole": "gazole_nyh", "e10": "essence_nyh"}


@dataclass(frozen=True)
class Reglage:
    fenetre: int = 730          # jours d'apprentissage
    perte: str = "absolue"      # "carree" ou "absolue"
    variante: str = "complet"   # "complet", "symetrique" ou "sans_gros"
    delai_gros: int = 3         # jours entre date de valeur et disponibilité
    pas: int = 7                # jours entre deux estimations


# Versions publiées. Une version ne change jamais : une amélioration prend un nouveau nom.
VERSIONS = {
    "ecm-v1": Reglage(730, "absolue", "complet"),        # la seule jugée pour la victoire
    "ecm-sym-v1": Reglage(730, "absolue", "symetrique"),
    "sans-gros-v1": Reglage(730, "absolue", "sans_gros"),
}


def remise_ttc(dates: pd.DatetimeIndex, chemin: str | Path = EVENEMENTS) -> pd.Series:
    """Remise de l'État en c/L TTC à chaque date (0 en dehors)."""
    ev = pd.read_csv(chemin, parse_dates=["date_effet", "date_fin"])
    s = pd.Series(0.0, index=dates)
    for _, r in ev[ev["type"] == "remise"].iterrows():
        s[(dates >= r["date_effet"]) & (dates <= r["date_fin"])] = float(r["montant_ttc_c_l"])
    return s


def variables(ttc: pd.Series, gros: pd.Series, carburant: str, r: Reglage) -> pd.DataFrame:
    """Variables connues à l'origine J, une ligne par jour J. ttc en €/L, gros en c€/L."""
    jours = ttc.index
    un_plus_tva = 1 + taux_tva(jours)
    ht = (ttc * 100 + remise_ttc(jours)) / un_plus_tva - accise_effective(jours, carburant) * 100
    pompe = ttc * 100 / un_plus_tva
    g = gros.dropna().reindex(pd.date_range(gros.index.min(), jours.max())).ffill()
    connu = g.shift(r.delai_gros, freq="D").reindex(jours)  # dernière cotation publiée à J

    x = pd.DataFrame(index=jours)
    hier = pompe.shift(1)
    x["elan_2j"] = hier - pompe.shift(3)
    x["elan_7j"] = hier - pompe.shift(8)
    if r.variante != "sans_gros":
        marge = ht.shift(1) - connu
        ecart = marge - marge.rolling(365, min_periods=180).median()
        bruts = {"ecart": ecart,
                 "gros_4j": connu - connu.shift(4),
                 "gros_4_11j": connu.shift(4) - connu.shift(11),
                 "gros_11_21j": connu.shift(11) - connu.shift(21)}
        for nom, v in bruts.items():
            if r.variante == "symetrique":
                x[nom] = v
            else:
                x[nom + "_haut"] = v.clip(lower=0)
                x[nom + "_bas"] = v.clip(upper=0)
    for j in range(6):
        x[f"jour_{j}"] = (jours.dayofweek == j).astype(float)
    x["constante"] = 1.0
    return x


def _estimer(x: np.ndarray, y: np.ndarray, perte: str) -> np.ndarray:
    crete = 1e-6 * len(y) * np.eye(x.shape[1])
    b = np.linalg.solve(x.T @ x + crete, x.T @ y)
    if perte == "absolue":  # moindres écarts absolus par repondération
        for _ in range(30):
            p = 1 / np.maximum(np.abs(y - x @ b), 0.02)
            xp = x * p[:, None]
            nouveau = np.linalg.solve(xp.T @ x + crete, xp.T @ y)
            if np.max(np.abs(nouveau - b)) < 1e-5:
                return nouveau
            b = nouveau
    return b


def _ruptures(jours: pd.DatetimeIndex, carburant: str) -> np.ndarray:
    """Vrai les jours où la taxe ou la remise change."""
    niveau = accise_effective(jours, carburant) * 100 + taux_tva(jours) * 1000 - remise_ttc(jours)
    return niveau.diff().abs().gt(1e-9).to_numpy()


def prevoir(ttc: pd.Series, gros: pd.Series, carburant: str, reglage: Reglage = Reglage(),
            horizons=range(1, 8), debut="2012-05-01") -> pd.DataFrame:
    """Prévisions en walk-forward, format carbu.evaluation (variation TTC en c/L)."""
    if not ttc.index.equals(pd.date_range(ttc.index.min(), ttc.index.max())):
        raise ValueError("la série de prix doit être quotidienne et sans trou")
    x = variables(ttc, gros, carburant, reglage)
    jours, xv = x.index, x.to_numpy()
    complet = np.isfinite(xv).all(axis=1)
    un_plus_tva = 1 + taux_tva(jours).to_numpy()
    pompe = ttc.to_numpy() * 100
    cumul = np.concatenate([[0], np.cumsum(_ruptures(jours, carburant))])
    n, sorties = len(jours), []
    premier = int(jours.searchsorted(pd.Timestamp(debut)))
    for h in horizons:
        y = np.full(n, np.nan)
        y[:n - h] = (pompe[h:] - pompe[:n - h]) / un_plus_tva[:n - h]
        # apprentissage sans les fenêtres qui touchent un changement de taxe ou de remise
        i = np.arange(n)
        propre = cumul[np.minimum(i + h, n - 1) + 1] - cumul[np.maximum(i - 13, 0)] == 0
        for j0 in range(premier, n, reglage.pas):
            dernier = j0 - 1 - h                      # sa cible J+h est connue la veille de j0
            t = np.arange(max(0, dernier - reglage.fenetre + 1), dernier + 1)
            t = t[complet[t] & propre[t] & np.isfinite(y[t])]
            if len(t) < 200:
                continue
            b = _estimer(xv[t], y[t], reglage.perte)
            cible = np.arange(j0, min(j0 + reglage.pas, n))
            cible = cible[complet[cible]]
            sorties.append(pd.DataFrame({
                "carburant": carburant, "origine": jours[cible], "horizon": h,
                "variation_predite_c": xv[cible] @ b * un_plus_tva[cible - 1]}))
    return pd.concat(sorties, ignore_index=True)
