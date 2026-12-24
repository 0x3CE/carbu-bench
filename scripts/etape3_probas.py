#!/usr/bin/env python3
"""Étape 3 : les probabilités annoncées sont-elles justes ? (protocole dans JOURNAL.md)

Usage : python3 scripts/etape3_probas.py     Écrit resultats/etape3_probas.md
"""
from __future__ import annotations

import sys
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

BRUT = RACINE / "data" / "brut"
JUGES = ["gazole", "e10"]
PERIODES = [("2015-2026", 2015, 2026), ("2015-2021", 2015, 2021), ("2022", 2022, 2022),
            ("2023-2025", 2023, 2025), ("2026", 2026, 2026)]


def main() -> int:
    series = serie_quotidienne(lire_brut(BRUT / "prix_quotidiens.csv"), "moyenne")
    gros = cotations_c_l(lire_fred(BRUT / "eia_fred.csv"), lire_bce(BRUT / "bce_eurusd.csv"))

    def previsions(c, version, debut, fin=None):
        ttc = series[c].dropna()[:fin]
        return evaluer(ttc.to_frame(c), prevoir(ttc, gros[PRODUIT[c]], c, VERSIONS[version], [7], debut))

    # 1. Choix de la fenêtre, données coupées à fin 2014
    dev = {c: previsions(c, "ecm-v1", "2012-05-01", "2014-12-31") for c in JUGES}
    scores = {}
    for n in (90, 180, 365):
        x = [ajouter_probabilites(e, n) for e in dev.values()]
        scores[n] = sum(rps(d[d.origine >= "2013-05-15"]).mean() for d in x) / 2
    choisi = min(scores, key=scores.get)

    # 2. Jugement
    md = ["# Étape 3 : les probabilités sont-elles justes ?", "",
          "J+7, hors échantillon. Baisse ≤ −1 c/L, hausse ≥ +1 c/L, stable entre les deux.", "",
          "## Fenêtre d'erreurs passées, choisie sur 2013-05 à 2014-12", "",
          "| Jours | RPS moyen (plus bas = mieux) |", "|---|---|"]
    md += [f"| {n} | {s:.4f}{' **choisi**' if n == choisi else ''} |" for n, s in scores.items()]
    tout = {}
    for v in VERSIONS:
        for c in JUGES:
            e = previsions(c, v, "2012-05-01")
            naif = e.assign(variation_predite_c=0.0, erreur_c=e["variation_realisee_c"])
            e, naif = ajouter_probabilites(e, choisi), ajouter_probabilites(naif, choisi)
            e["rps"], e["rps_naif"] = rps(e), rps(naif)
            tout[v, c] = e[e.origine >= "2015-01-01"]
    md += ["", "## Gain des probabilités sur un naïf qui annonce les fréquences récentes", "",
           "| Version | Carburant | Période | Gain RPS | p | Intervalle 80 % : couverture réelle |",
           "|---|---|---|---|---|---|"]
    for (v, c), e in tout.items():
        for nom, a, b in PERIODES if v == "ecm-v1" else PERIODES[:1]:
            x = e[e.origine.dt.year.between(a, b)]
            p = diebold_mariano(x.rps, x.rps_naif, 7)["p"]
            couv = x.variation_realisee_c.between(x.q10_c, x.q90_c).mean()
            md.append(f"| {v} | {c} | {nom} | {100 * (1 - x.rps.mean() / x.rps_naif.mean()):+.1f} % "
                      f"| {'< 0.001' if p < 0.001 else f'{p:.3f}'} | {100 * couv:.0f} % |")
    x = pd.concat([tout["ecm-v1", c] for c in JUGES])
    paires = pd.concat([
        pd.DataFrame({"issue": "baisse", "p": x.p_baisse, "vrai": x.variation_realisee_c <= -1}),
        pd.DataFrame({"issue": "stable", "p": x.p_stable, "vrai": x.variation_realisee_c.abs() < 1}),
        pd.DataFrame({"issue": "hausse", "p": x.p_hausse, "vrai": x.variation_realisee_c >= 1})])
    paires["tranche"] = pd.cut(paires.p, [0, .2, .4, .6, .8, 1])
    md += ["", "## Annoncé contre observé (ecm-v1, deux carburants, 2015-2026)", "",
           "| Issue | Probabilité annoncée | Moyenne annoncée | Fréquence observée | n |", "|---|---|---|---|---|"]
    for (i, t), g in paires.groupby(["issue", "tranche"], observed=True):
        md.append(f"| {i} | {100 * t.left:.0f}-{100 * t.right:.0f} % | {100 * g.p.mean():.0f} % "
                  f"| {100 * g.vrai.mean():.0f} % | {len(g)} |")
    (RACINE / "resultats" / "etape3_probas.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
