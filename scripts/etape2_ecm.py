#!/usr/bin/env python3
"""Étape 2 : modèle à correction d'erreur asymétrique contre le naïf, hors échantillon.

Protocole figé dans JOURNAL.md avant les résultats : réglage choisi à J+7 sur
2012-05 à 2014-12, jugement sur 2015-01 à aujourd'hui.
Usage : python3 scripts/etape2_ecm.py     Écrit resultats/etape2_ecm.md et .csv
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

import carbu  # noqa: E402,F401  (avant NumPy)
import pandas as pd  # noqa: E402

from carbu.evaluation import diebold_mariano, evaluer  # noqa: E402
from carbu.marches import cotations_c_l, lire_bce, lire_fred  # noqa: E402
from carbu.modele_ecm import PRODUIT, Reglage, prevoir  # noqa: E402
from carbu.prix_quotidiens import lire_brut, serie_quotidienne  # noqa: E402

BRUT = RACINE / "data" / "brut"
JUGES = ["gazole", "e10"]
REGLAGE_DU, REGLAGE_AU, JUGE_DU = "2012-05-01", "2014-12-31", "2015-01-01"
GRILLE = [Reglage(fenetre=f, perte=p) for f, p in product((365, 730, 1095), ("carree", "absolue"))]
PERIODES = [("2015-2026", 2015, 2026), ("2015-2021", 2015, 2021), ("2022", 2022, 2022),
            ("2023-2025", 2023, 2025), ("2026", 2026, 2026)]


def calculer(tache):
    ttc, gros, carburant, reglage, horizons, debut, fin = tache
    if fin:
        ttc = ttc[:fin]
    e = evaluer(ttc.to_frame(carburant), prevoir(ttc, gros, carburant, reglage, horizons, debut))
    e["naif_c"] = e["variation_realisee_c"].abs()
    return e.sort_values("origine")


def ligne(x: pd.DataFrame, h: int) -> dict:
    dm = diebold_mariano(x["abs_c"], x["naif_c"], h)
    return {"naif": x["naif_c"].mean(), "modele": x["abs_c"].mean(),
            "gain": 100 * (1 - x["abs_c"].mean() / x["naif_c"].mean()), "p": dm["p"], "n": dm["n"]}


def fmt(l: dict) -> str:
    p = "< 0,001" if l["p"] < 0.001 else f"{l['p']:.3f}".replace(".", ",")
    return f"{l['naif']:.2f} | {l['modele']:.2f} | {l['gain']:+.1f} % | {p} | {l['n']}"


def main() -> int:
    series = serie_quotidienne(lire_brut(BRUT / "prix_quotidiens.csv"), "moyenne")
    gros = cotations_c_l(lire_fred(BRUT / "eia_fred.csv"), lire_bce(BRUT / "bce_eurusd.csv"))

    def tache(c, r, horizons, debut, fin=None):
        return (series[c].dropna(), gros[PRODUIT[c]], c, r, horizons, debut, fin)

    with ThreadPoolExecutor(6) as pool:
        # 1. Réglage, sur 2012-05 à 2014-12 seulement (les données suivantes sont coupées)
        essais = [(r, c) for r in GRILLE for c in JUGES]
        res = pool.map(calculer, [tache(c, r, [7], REGLAGE_DU, REGLAGE_AU) for r, c in essais])
        ratios = {}
        for (r, c), e in zip(essais, res):
            ratios.setdefault(r, {})[c] = e["abs_c"].mean() / e["naif_c"].mean()
        choisi = min(ratios, key=lambda r: sum(ratios[r].values()))

        # 2. Jugement, sur 2015 et après
        autres = {"symétrique": Reglage(choisi.fenetre, choisi.perte, "symetrique"),
                  "sans prix de gros": Reglage(choisi.fenetre, choisi.perte, "sans_gros"),
                  "délai de 2 jours": Reglage(choisi.fenetre, choisi.perte, delai_gros=2),
                  "délai de 5 jours": Reglage(choisi.fenetre, choisi.perte, delai_gros=5)}
        principal = [pool.submit(calculer, tache(c, choisi, [h], JUGE_DU)) for c in JUGES for h in range(1, 8)]
        annexes = {(n, c): pool.submit(calculer, tache(c, r, [7], JUGE_DU))
                   for n, r in autres.items() for c in JUGES}
        e = pd.concat([f.result() for f in principal], ignore_index=True)
        annexes = {k: f.result() for k, f in annexes.items()}

    e["annee"] = e["origine"].dt.year
    md = ["# Étape 2 : modèle à correction d'erreur asymétrique", "",
          "Hors échantillon, en walk-forward. MAE en c/L TTC. Gain positif : le modèle bat le naïf.",
          "p : test de Diebold-Mariano contre le naïf (HAC, correction HLN).", "",
          "## Réglage choisi (J+7, 2012-05 à 2014-12)", "",
          "| Fenêtre (jours) | Perte | Gazole, MAE / naïf | E10, MAE / naïf | |", "|---|---|---|---|---|"]
    md += [f"| {r.fenetre} | {r.perte} | {v['gazole']:.3f} | {v['e10']:.3f} | {'**choisi**' if r == choisi else ''} |"
           for r, v in ratios.items()]
    md += ["", "## J+7, l'horizon jugé", "",
           "| Carburant | Période | Naïf | Modèle | Gain | p | n |", "|---|---|---|---|---|---|---|"]
    for c in JUGES:
        for nom, a, b in PERIODES:
            md.append(f"| {c} | {nom} | {fmt(ligne(e[(e.carburant == c) & (e.horizon == 7) & e.annee.between(a, b)], 7))} |")
    md += ["", "## Tous les horizons, 2015-2026", "",
           "| Carburant | Horizon | Naïf | Modèle | Gain | p | n |", "|---|---|---|---|---|---|---|"]
    for (c, h), x in e.groupby(["carburant", "horizon"], sort=False):
        md.append(f"| {c} | J+{h} | {fmt(ligne(x, h))} |")
    md += ["", "## Variantes à J+7, 2015-2026", "",
           "| Variante | Carburant | Naïf | Modèle | Gain | p | n |", "|---|---|---|---|---|---|---|"]
    for (nom, c), x in annexes.items():
        md.append(f"| {nom} | {c} | {fmt(ligne(x, 7))} |")
    md += ["", "## Gain à J+7 par année (%)", "", "| Année | Gazole | E10 |", "|---|---|---|"]
    for an, x in e[e.horizon == 7].groupby("annee"):
        g = {c: ligne(x[x.carburant == c], 7)["gain"] for c in JUGES}
        md.append(f"| {an} | {g['gazole']:+.1f} | {g['e10']:+.1f} |")
    (RACINE / "resultats" / "etape2_ecm.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    e.groupby(["carburant", "annee", "horizon"]).agg(
        mae_naif_c=("naif_c", "mean"), mae_modele_c=("abs_c", "mean"), n=("abs_c", "size")
    ).to_csv(RACINE / "resultats" / "etape2_ecm.csv", float_format="%.4f")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
