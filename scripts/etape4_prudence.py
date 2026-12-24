#!/usr/bin/env python3
"""Étape 4 : corriger la surconfiance améliore-t-il ecm-v1 ? (protocole dans JOURNAL.md)

Usage : python3 scripts/etape4_prudence.py     Écrit resultats/etape4_prudence.md
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

import carbu  # noqa: E402,F401  (avant NumPy)
import pandas as pd  # noqa: E402

from carbu.evaluation import diebold_mariano, evaluer  # noqa: E402
from carbu.marches import cotations_c_l, lire_bce, lire_fred  # noqa: E402
from carbu.modele_ecm import PRODUIT, VERSIONS, prevoir  # noqa: E402
from carbu.prix_quotidiens import lire_brut, serie_quotidienne  # noqa: E402
from carbu.probabilites import ajouter_probabilites, rps  # noqa: E402
from carbu.prudence import melanger_chances, reduire_amplitude  # noqa: E402

BRUT = RACINE / "data" / "brut"
JUGES, ERREURS, FENETRES = ["gazole", "e10"], 180, (365, 730)
PERIODES = [("2015-2026", 2015, 2026), ("2015-2021", 2015, 2021), ("2022", 2022, 2022),
            ("2023-2025", 2023, 2025), ("2026", 2026, 2026)]
CORRECTIONS = {
    "A amplitude": lambda e, f: ajouter_probabilites(reduire_amplitude(e, f), ERREURS),
    "B chances": lambda e, f: melanger_chances(ajouter_probabilites(e, ERREURS), f, ERREURS),
    "C les deux": lambda e, f: melanger_chances(ajouter_probabilites(reduire_amplitude(e, f), ERREURS), f, ERREURS),
}


def main() -> int:
    series = serie_quotidienne(lire_brut(BRUT / "prix_quotidiens.csv"), "moyenne")
    gros = cotations_c_l(lire_fred(BRUT / "eia_fred.csv"), lire_bce(BRUT / "bce_eurusd.csv"))

    def previsions(tache):
        c, fin = tache
        ttc = series[c].dropna()[:fin]
        return evaluer(ttc.to_frame(c), prevoir(ttc, gros[PRODUIT[c]], c, VERSIONS["ecm-v1"], [7], "2012-05-01"))

    taches = [(c, fin) for fin in ("2014-12-31", None) for c in JUGES]
    with ThreadPoolExecutor() as pool:
        calcul = dict(zip(taches, pool.map(previsions, taches)))

    def garder(x, du):
        return x[x.origine >= du].assign(rps=lambda d: rps(d))

    md = ["# Étape 4 : corriger la surconfiance de ecm-v1", "",
          "J+7, hors échantillon. Gain positif : la correction bat ecm-v1. MAE en c/L.", "",
          "## Fenêtre choisie sur 2013-05 à 2014-12", "", "| Correction | 365 jours | 730 jours |", "|---|---|---|"]
    choix = {}
    for nom, corriger in CORRECTIONS.items():
        critere = "abs_c" if nom.startswith("A") else "rps"
        s = {f: sum(garder(corriger(calcul[c, "2014-12-31"], f), "2013-05-15")[critere].mean() for c in JUGES) / 2
             for f in FENETRES}
        choix[nom] = min(s, key=s.get)
        md.append(f"| {nom} ({'MAE' if critere == 'abs_c' else 'RPS'}) | "
                  + " | ".join(f"{v:.4f}{' **choisi**' if f == choix[nom] else ''}" for f, v in s.items()) + " |")

    base = {c: garder(ajouter_probabilites(calcul[c, None], ERREURS), "2015-01-01") for c in JUGES}
    tout = {(n, c): garder(f(calcul[c, None], choix[n]), "2015-01-01") for n, f in CORRECTIONS.items() for c in JUGES}
    md += ["", "## Jugement", "", "| Correction | Carburant | Période | MAE ecm-v1 → corrigé | Gain | p | Gain RPS | p |",
           "|---|---|---|---|---|---|---|---|"]
    fmt = lambda p: "< 0.001" if p < 0.001 else f"{p:.3f}"  # noqa: E731
    for (n, c), e in tout.items():
        for nom, a, b in PERIODES:
            x, r = (d[d.origine.dt.year.between(a, b)] for d in (e, base[c]))
            if n.startswith("B"):
                mae = "inchangée | | "
            else:
                mae = (f"{r.abs_c.mean():.2f} → {x.abs_c.mean():.2f} | {100 * (1 - x.abs_c.mean() / r.abs_c.mean()):+.1f} % "
                       f"| {fmt(diebold_mariano(x.abs_c, r.abs_c, 7)['p'])}")
            md.append(f"| {n} | {c} | {nom} | {mae} | {100 * (1 - x.rps.mean() / r.rps.mean()):+.1f} % "
                      f"| {fmt(diebold_mariano(x.rps, r.rps, 7)['p'])} |")
    md += ["", "## Annoncé contre observé, baisse et hausse réunies", "",
           "| Version | " + " | ".join(f"{t}-{t + 20} %" for t in range(0, 100, 20)) + " |", "|---|" + "---|" * 5]
    for n in ["ecm-v1", *CORRECTIONS]:
        x = pd.concat([base[c] if n == "ecm-v1" else tout[n, c] for c in JUGES])
        q = pd.concat([pd.DataFrame({"p": x.p_baisse, "v": x.variation_realisee_c <= -1}),
                       pd.DataFrame({"p": x.p_hausse, "v": x.variation_realisee_c >= 1})])
        g = q.groupby(pd.cut(q.p, [0, .2, .4, .6, .8, 1]), observed=False)
        md.append(f"| {n} | " + " | ".join(f"{100 * d.p.mean():.0f} → {100 * d.v.mean():.0f} % (n = {len(d)})" if len(d) else "–"
                                           for _, d in g) + " |")
    md += ["", "Facteur d'amplitude moyen (A) : " + ", ".join(f"{c} {tout['A amplitude', c].facteur.mean():.2f}" for c in JUGES)
           + ". Dernier connu : " + ", ".join(f"{c} {tout['A amplitude', c].facteur.iloc[-1]:.2f}" for c in JUGES) + "."]
    (RACINE / "resultats" / "etape4_prudence.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
