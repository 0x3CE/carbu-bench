#!/usr/bin/env python3
"""Étape 4 : modèles mis en concurrence et mélangés, contre ecm-v1 et le naïf (protocole dans JOURNAL.md)

Usage : python3 scripts/etape4_melange.py     Écrit resultats/etape4_melange.md et .csv (environ 3 minutes)
Un sous-programme par horizon, quatre à la fois.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

import carbu  # noqa: E402,F401  (avant NumPy)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from carbu import experts  # noqa: E402
from carbu.evaluation import diebold_mariano  # noqa: E402
from carbu.marches import cotations_c_l, lire_bce, lire_fred  # noqa: E402
from carbu.melange import MELANGES, chances, moyenne  # noqa: E402
from carbu.prix_quotidiens import lire_brut, serie_quotidienne  # noqa: E402
from carbu.probabilites import ajouter_probabilites, rps  # noqa: E402

BRUT, SORTIE = RACINE / "data" / "brut", RACINE / "resultats"
JUGES, REF = ["gazole", "e10"], "ecm-v1"
DEBUT, COMPLET = "2009-06-01", "2010-09-20"  # premier jour où tous les experts existent
CHOIX, JUGE_DU = slice("2013-05-15", "2014-12-24"), "2015-01-01"
PERIODES = [("2015-2026", 2015, 2026), ("2015-2021", 2015, 2021), ("2022", 2022, 2022),
            ("2023-2025", 2023, 2025), ("2026", 2026, 2026)]


def calculer(h: int, dossier: Path) -> None:
    series = serie_quotidienne(lire_brut(BRUT / "prix_quotidiens.csv"), "moyenne")
    gros = cotations_c_l(lire_fred(BRUT / "eia_fred.csv"), lire_bce(BRUT / "bce_eurusd.csv"))
    for c, x in experts.tous(series, gros, h, DEBUT).items():
        x.assign(y=(series[c].shift(-h) - series[c]) * 100)[COMPLET:].to_pickle(dossier / f"{c}_{h}.pkl")


def annees(x, a, b):
    return x[(x.index.year >= a) & (x.index.year <= b)]


def fmt(p: float) -> str:
    return "< 0.001" if p < 0.001 else f"{p:.3f}"


def avec_erreurs(p: pd.Series, y: pd.Series, h: int) -> pd.DataFrame:
    """Format attendu par carbu.probabilites : chances de l'étape 3 (180 dernières erreurs)."""
    e = pd.DataFrame({"origine": p.index, "horizon": h, "variation_predite_c": p.values,
                      "variation_realisee_c": y.values, "erreur_c": (y - p).values}).dropna()
    return ajouter_probabilites(e, 180).set_index("origine")


def main() -> int:
    with tempfile.TemporaryDirectory() as t:
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda h: subprocess.run([sys.executable, "-E", __file__, str(h), t], check=True), range(1, 8)))
        x = {(c, h): pd.read_pickle(Path(t) / f"{c}_{h}.pkl") for c in JUGES for h in range(1, 8)}
    y = {k: d.pop("y") for k, d in x.items()}
    j7 = {c: (x[c, 7], y[c, 7]) for c in JUGES}

    # 1. Choix du mélange, puis du réglage des chances, avant 2015
    s = {n: np.mean([(f(e, v, 7) - v)[CHOIX].abs().mean() / v[CHOIX].abs().mean() for e, v in j7.values()])
         for n, f in MELANGES.items()}
    choisi = min(s, key=s.get)
    if MELANGES[choisi] is not moyenne:
        raise RuntimeError(f"le mélange choisi ({choisi}) n'est plus celui de {experts.VERSION}")
    md = [f"# Étape 4 : mélange de modèles (`{experts.VERSION}`)", "",
          "Hors échantillon, MAE en c/L. Experts : " + ", ".join(f"`{n}`" for n in experts.NOMS) + ".", "",
          "## Mélange choisi sur 2013-05 à 2014-12, à J+7", "", "| Mélange | MAE / MAE du naïf |", "|---|---|"]
    md += [f"| {n} | {v:.4f}{' **choisi**' if n == choisi else ''} |" for n, v in s.items()]
    grille = [dict(zip(experts.CHANCES, g)) for g in product((365, 730), (15, 30, 60), (0, .25, .5))]
    scores = []
    for g in grille:
        q = [chances(moyenne(e, v, 7)[:CHOIX.stop], v[:CHOIX.stop], 7, **g)[CHOIX].assign(variation_realisee_c=v[CHOIX])
             for e, v in j7.values()]
        scores.append(np.mean([rps(d).mean() for d in q]))
    if grille[int(np.argmin(scores))] != experts.CHANCES:
        raise RuntimeError("le réglage des chances n'est plus celui de la version")
    md += ["", f"Chances : {experts.CHANCES}, meilleur RPS ({min(scores):.4f}) des {len(grille)} réglages essayés "
           f"sur la même période (le pire : {max(scores):.4f})."]

    # 2. Jugement de l'erreur
    md += ["", "## Erreur, tous horizons, 2015-2026", "",
           f"| Carburant | Horizon | Naïf | {REF} | Mélange | Gain / naïf | p | Gain / {REF} | p |", "|" + "---|" * 9]
    lignes = []
    for (c, h), e in x.items():
        d = pd.DataFrame({"n": y[c, h].abs(), "r": (e[REF] - y[c, h]).abs(),
                          "m": (moyenne(e, None, h) - y[c, h]).abs()})[JUGE_DU:].dropna()
        m = d.mean()
        md.append(f"| {c} | J+{h} | {m.n:.2f} | {m.r:.2f} | {m.m:.2f} | {100 * (1 - m.m / m.n):+.1f} % "
                  f"| {fmt(diebold_mariano(d.m, d.n, h)['p'])} | {100 * (1 - m.m / m.r):+.1f} % "
                  f"| {fmt(diebold_mariano(d.m, d.r, h)['p'])} |")
        lignes.append({"carburant": c, "horizon": h, "mae_modele_c": m.m, "mae_naif_c": m.n, "n": len(d)})
    pd.DataFrame(lignes).to_csv(SORTIE / "etape4_melange.csv", index=False, float_format="%.4f")

    noms = [*experts.NOMS, *MELANGES]
    md += ["", "## J+7 par période : MAE de chaque expert et de chaque mélange", "",
           "| Carburant | Période | " + " | ".join(noms) + " |", "|" + "---|" * (2 + len(noms))]
    for c, (e, v) in j7.items():
        d = e.assign(**{n: f(e, v, 7) for n, f in MELANGES.items()}).sub(v, axis=0).abs()[JUGE_DU:].dropna()
        for nom, a, b in PERIODES:
            m = annees(d, a, b).mean()
            md.append(f"| {c} | {nom} | " + " | ".join(f"{m[n]:.2f}" for n in noms) + " |")

    # 3. Jugement des chances
    md += ["", "## Chances à J+7", "",
           f"| Carburant | Période | Gain RPS / {REF} | p | Intervalle 80 %, couverture {REF} | mélange |", "|" + "---|" * 6]
    paires = []
    for c, (e, v) in j7.items():
        p = moyenne(e, v, 7)
        q = chances(p, v, 7, **experts.CHANCES).assign(variation_realisee_c=v)[JUGE_DU:].dropna()
        r = avec_erreurs(e[REF], v, 7).reindex(q.index)
        for nom, a, b in PERIODES:
            m, n = annees(q, a, b), annees(r, a, b)
            couv = [100 * d.variation_realisee_c.between(d.q10_c, d.q90_c).mean() for d in (n, m)]
            md.append(f"| {c} | {nom} | {100 * (1 - rps(m).mean() / rps(n).mean()):+.1f} % "
                      f"| {fmt(diebold_mariano(rps(m), rps(n), 7)['p'])} | {couv[0]:.0f} % | {couv[1]:.0f} % |")
        w = q.variation_realisee_c
        paires += [pd.DataFrame({"issue": i, "p": q["p_" + i], "vrai": vrai})
                   for i, vrai in (("baisse", w <= -1), ("stable", w.abs() < 1), ("hausse", w >= 1))]
    paires = pd.concat(paires)
    paires["tranche"] = pd.cut(paires.p, [0, .2, .4, .6, .8, 1])
    md += ["", "## Annoncé contre observé (deux carburants, 2015-2026)", "",
           "| Issue | Probabilité annoncée | Moyenne annoncée | Fréquence observée | n |", "|---|---|---|---|---|"]
    for (i, t), g in paires.groupby(["issue", "tranche"], observed=True):
        md.append(f"| {i} | {100 * t.left:.0f}-{100 * t.right:.0f} % | {100 * g.p.mean():.0f} % "
                  f"| {100 * g.vrai.mean():.0f} % | {len(g)} |")
    (SORTIE / "etape4_melange.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 3:
        calculer(int(sys.argv[1]), Path(sys.argv[2]))
    else:
        sys.exit(main())
