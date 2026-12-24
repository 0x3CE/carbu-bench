"""Modèles mis en concurrence, puis mélangés. Tout est en walk-forward.

Même information que modele_ecm : pompe jusqu'à J−1, gros jusqu'à la date de valeur J−3.
Un bloc de prévisions commençant à j0 n'apprend que sur des cibles connues la veille de j0.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from carbu.boosting import Boosting
from carbu.fiscalite import accise_effective, taux_tva
from carbu.melange import chances, moyenne
from carbu.modele_ecm import PRODUIT, VERSIONS, Reglage, _estimer, _ruptures, prevoir, variables

LINEAIRES = {**VERSIONS, "sym-1an": Reglage(365, "absolue", "symetrique"), "sym-5ans": Reglage(1825, "absolue", "symetrique")}
SYMETRIQUE, FENETRE, DELAI = "ecm-sym-v1", 1825, 3
NOMS = ["naif", *LINEAIRES, "riche", "boost"]


def _serie(series: pd.DataFrame, c: str) -> pd.Series:
    """Prix d'un carburant depuis son premier relevé. Le jour J peut être présent, avec un prix inconnu."""
    return series[c].loc[series[c].first_valid_index():]


def volatilite(ttc: pd.Series) -> pd.Series:
    """Ampleur récente des variations sur 7 jours, en c/L, connue la veille."""
    d = (ttc * 100).diff(7).shift(1)
    return np.sqrt((d ** 2).ewm(halflife=45, min_periods=60).mean()).clip(lower=0.4)


def variables_riches(series: pd.DataFrame, gros: pd.DataFrame, c: str) -> pd.DataFrame:
    """Variables de la version symétrique, plus Brent, autre carburant et élans longs, divisées par la volatilité."""
    ttc = _serie(series, c)
    jours, v = ttc.index, volatilite(ttc)
    x = variables(ttc, gros[PRODUIT[c]], c, Reglage(variante="symetrique"))
    jour = x.filter(like="jour_")
    x = x.drop(columns=[*jour.columns, "constante"])
    autre = next(k for k in PRODUIT if k != c)
    pompe = ttc * 100 / (1 + taux_tva(jours))
    for n in (14, 28):
        x[f"elan_{n}j"] = pompe.shift(1) - pompe.shift(1 + n)
    x["elan_autre_7j"] = ((series[autre].shift(1) - series[autre].shift(8)) * 100).reindex(jours)
    marge = pompe.shift(1) - accise_effective(jours, c) * 100
    for nom, serie in (("brent", gros["brent"]), ("autre", gros[PRODUIT[autre]]), ("sien", gros[PRODUIT[c]])):
        g = serie.dropna().reindex(pd.date_range(gros.index.min(), jours.max())).ffill().shift(DELAI, freq="D").reindex(jours)
        if nom != "sien":
            x[f"{nom}_4j"], x[f"{nom}_4_11j"] = g - g.shift(4), g.shift(4) - g.shift(11)
        else:
            x["gros_1j"], x["gros_21_42j"] = g - g.shift(1), g.shift(21) - g.shift(42)
            m = marge - g
            x["ecart_60j"] = m - m.rolling(60, min_periods=40).median()
    x = x.div(v, axis=0)
    x["log_volatilite"] = np.log(v)
    x["gazole"] = float(c == "gazole")
    return x.join(jour).assign(constante=1.0)


def lineaires(series, gros, c, h, debut) -> pd.DataFrame:
    """Une colonne par version linéaire, index origine."""
    ttc = _serie(series, c)
    return pd.DataFrame({n: prevoir(ttc, gros[PRODUIT[c]], c, r, [h], debut).set_index("origine")["variation_predite_c"]
                         for n, r in LINEAIRES.items()})


def appris_ensemble(series, gros, lin: dict, h: int, debut, pas: int = 28) -> dict:
    """Experts « riche » et « boost », appris sur les deux carburants réunis. Renvoie {carburant: DataFrame}."""
    blocs = []
    for c in PRODUIT:
        ttc = _serie(series, c)
        x, v = variables_riches(series, gros, c), volatilite(ttc)
        y = (ttc.shift(-h) - ttc) * 100
        r = np.concatenate([[0], np.cumsum(_ruptures(ttc.index, c))])
        i = np.arange(len(ttc))
        propre = r[np.minimum(i + h, len(i) - 1) + 1] - r[np.maximum(i - 13, 0)] == 0
        blocs.append(pd.DataFrame({"c": c, "y": y, "v": v, "propre": propre, "sym": lin[c][SYMETRIQUE].reindex(ttc.index)}).join(x))
    d = pd.concat(blocs).rename_axis("origine").reset_index()
    noms = [k for k in d if k not in ("origine", "c", "y", "v", "propre", "sym")]
    xv, dates, v = d[noms].to_numpy(dtype=float), d["origine"].to_numpy(), d["v"].to_numpy()
    complet = np.isfinite(xv).all(axis=1) & np.isfinite(v)
    y, sym, propre = d["y"].to_numpy(), d["sym"].to_numpy(), d["propre"].to_numpy()
    cible_z, reste_z = y / v, (y - sym) / v
    xb = np.column_stack([xv, sym / v])
    sorties = np.full((len(d), 2), np.nan)
    for j0 in pd.date_range(debut, series.index.max(), freq=f"{pas}D"):
        ici = complet & (dates >= np.datetime64(j0)) & (dates < np.datetime64(j0 + pd.Timedelta(days=pas)))
        su = complet & propre & np.isfinite(y) & (dates < np.datetime64(j0 - pd.Timedelta(days=h))) \
            & (dates >= np.datetime64(j0 - pd.Timedelta(days=h + FENETRE)))
        if not ici.any() or su.sum() < 400:
            continue
        sorties[ici, 0] = xv[ici] @ _estimer(xv[su], cible_z[su], "absolue") * v[ici]
        su &= np.isfinite(sym)
        ici &= np.isfinite(sym)
        if su.sum() >= 600 and ici.any():
            sorties[ici, 1] = sym[ici] + Boosting().apprendre(xb[su], reste_z[su]).prevoir(xb[ici]) * v[ici]
    d[["riche", "boost"]] = sorties
    return {c: g.set_index("origine")[["riche", "boost"]] for c, g in d.groupby("c")}


def tous(series, gros, h: int, debut, debut_lineaires=None) -> dict:
    """Prévisions de tous les experts : {carburant: DataFrame, une colonne par nom de NOMS}."""
    lin = {c: lineaires(series, gros, c, h, debut_lineaires or debut) for c in PRODUIT}
    appris = appris_ensemble(series, gros, lin, h, debut)
    return {c: lin[c].join(appris[c]).assign(naif=0.0)[NOMS] for c in PRODUIT}


# --- melange-v1 : moyenne des sept experts, chances à l'échelle de l'agitation récente ---
VERSION = "melange-v1"
CHANCES = {"fenetre": 365, "demi_vie": 60, "ampleur": 0.25}  # choisis dans resultats/etape4_melange.md
BLOCS = 22          # blocs de 28 jours rejoués pour connaître les erreurs récentes
HISTORIQUE = 3700   # jours de prix et de gros nécessaires


def prevoir_jour(series: pd.DataFrame, gros: pd.DataFrame, j: pd.Timestamp, h: int) -> dict:
    """{carburant: variation et chances} pour l'origine j. series va jusqu'à j (prix inconnu), gros jusqu'à j−3."""
    debut = j - pd.Timedelta(days=28 * BLOCS)
    x = tous(series, gros, h, debut, debut - pd.Timedelta(days=(FENETRE // 7 + 3) * 7))  # par semaines : j ouvre un bloc
    sortie = {}
    for c, e in x.items():
        e = e[debut:]
        if e.index.max() != j or e.loc[j].isna().any():
            raise RuntimeError(f"{VERSION} {c} J+{h} : un modèle n'a pas de prévision")
        p = moyenne(e, None, h)
        y = ((series[c].shift(-h) - series[c]) * 100).reindex(e.index)
        r = chances(p, y, h, **CHANCES).loc[j]
        if r.isna().any():
            raise RuntimeError(f"{VERSION} {c} J+{h} : pas assez d'erreurs passées")
        sortie[c] = {"variation_predite_c": float(p[j]), **r.to_dict()}
    return sortie
