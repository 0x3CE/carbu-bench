#!/usr/bin/env python3
"""Étape 1 : erreur de la prévision naïve (variation nulle), J+1 à J+7, par année.

Usage : python3 scripts/etape1_naif.py [chemin du fichier des prix quotidiens]
Écrit resultats/etape1_naif.md (tableaux) et resultats/etape1_naif.csv (synthèse par carburant, année, horizon).
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

import pandas as pd  # noqa: E402

from carbu.evaluation import evaluer, previsions_naives, resumer  # noqa: E402
from carbu.prix_quotidiens import lire_brut, serie_quotidienne  # noqa: E402

JUGES = ["gazole", "e10"]
HORIZONS = range(1, 8)
SEMAINE = ("2026-09-08", "2026-09-14")
CHIFFREX_ANNONCE = {3: 0.58, 7: 1.68}  # erreur en % annoncée par Chiffrex sur cette semaine


def en_markdown(df: pd.DataFrame, index: bool = True) -> str:
    """Tableau Markdown, sans dépendance (pandas.to_markdown exige tabulate)."""
    if index:
        df = df.reset_index()
    def cellule(v):
        if isinstance(v, float):
            return "" if pd.isna(v) else f"{v:g}"
        return str(v)
    lignes = ["| " + " | ".join(map(str, df.columns)) + " |",
              "|" + "|".join("---" for _ in df.columns) + "|"]
    lignes += ["| " + " | ".join(cellule(v) for v in ligne) + " |" for ligne in df.itertuples(index=False)]
    return "\n".join(lignes)


def tableau(df: pd.DataFrame, valeur: str, decimales: int) -> str:
    t = df.pivot(index="annee", columns="horizon", values=valeur).round(decimales)
    t.columns = [f"J+{h}" for h in t.columns]
    t.index.name = "Année"
    return en_markdown(t)


def periodes(e: pd.DataFrame) -> pd.DataFrame:
    an = e["cible"].dt.year
    etiquette = pd.Series("2007-2025 hors 2022", index=e.index)
    etiquette[an == 2022] = "2022"
    etiquette[an == 2026] = "2026"
    return e.assign(periode=etiquette)


def semaine(e: pd.DataFrame) -> str:
    lignes = []
    for sens, col in [("dates de calcul", "origine"), ("dates cibles", "cible")]:
        dans = e[e[col].between(*SEMAINE) & e["horizon"].isin(CHIFFREX_ANNONCE)]
        groupes = {"gazole": dans[dans.carburant == "gazole"],
                   "e10": dans[dans.carburant == "e10"],
                   "gazole + e10": dans[dans.carburant.isin(JUGES)],
                   "6 carburants": dans}
        for nom, g in groupes.items():
            for h, annonce in CHIFFREX_ANNONCE.items():
                x = g[g.horizon == h]
                lignes.append({"Lecture des dates": sens, "Carburants": nom, "Horizon": f"J+{h}",
                               "Naïf, erreur %": round(x.abs_pct.mean(), 2),
                               "Naïf, MAE c/L": round(x.abs_c.mean(), 2), "n": len(x),
                               "Chiffrex annonce %": annonce,
                               "Meilleur": "naïf" if x.abs_pct.mean() < annonce else "Chiffrex"})
    return en_markdown(pd.DataFrame(lignes), index=False)


def main() -> int:
    source = Path(sys.argv[1] if len(sys.argv) > 1 else RACINE / "data/brut/prix_quotidiens.csv")
    sha = hashlib.sha256(source.read_bytes()).hexdigest()
    serie = serie_quotidienne(lire_brut(source), "moyenne")
    e = evaluer(serie, previsions_naives(serie, HORIZONS))
    e["annee"] = e["cible"].dt.year

    sortie = RACINE / "resultats"
    sortie.mkdir(exist_ok=True)
    resumer(e, ["carburant", "annee", "horizon"]).to_csv(
        sortie / "etape1_naif.csv", index=False, float_format="%.4f")

    md = [
        "# Étape 1 : la prévision naïve",
        "",
        f"- Source : `{source.name}`, sha256 `{sha[:16]}…`, du {serie.index.min():%Y-%m-%d} "
        f"au {serie.index.max():%Y-%m-%d}.",
        "- Prix du jour : moyenne des instantanés (voir `JOURNAL.md`).",
        "- Naïf : variation nulle. Erreur = |P(J+h) − P(J)|, en c/L ; en % du prix réalisé.",
        "- L'année est celle de la date cible. 2022 et 2026 sont des régimes à part.",
        "- E10 disponible depuis le 2009-04-01.",
        "",
        "## Synthèse",
        "",
    ]
    p = resumer(periodes(e[e.carburant.isin(JUGES)]), ["carburant", "periode", "horizon"])
    for carb in JUGES:
        x = p[p.carburant == carb]
        for valeur, titre, dec in [("mae_c", "MAE (c/L)", 2), ("mape_pct", "erreur (%)", 3)]:
            t = x.pivot(index="periode", columns="horizon", values=valeur).round(dec)
            t.columns = [f"J+{h}" for h in t.columns]
            t.index.name = "Période"
            md += [f"**{carb}, {titre}**", "", en_markdown(t), ""]

    md += ["## Semaine du 8 au 14 septembre 2026", "",
           "Indicatif : on ignore la répartition par carburant de Chiffrex, et si ses dates "
           "sont celles du calcul ou de la cible. Les deux lectures sont testées.", "",
           semaine(e), ""]

    md += ["## Détail par année", ""]
    r = resumer(e[e.carburant.isin(JUGES)], ["carburant", "annee", "horizon"])
    for carb in JUGES:
        x = r[r.carburant == carb]
        md += [f"### {carb}, MAE (c/L)", "", tableau(x, "mae_c", 2), "",
               f"### {carb}, erreur (%)", "", tableau(x, "mape_pct", 3), ""]

    (sortie / "etape1_naif.md").write_text("\n".join(md), encoding="utf-8")
    print(f"écrit : {sortie / 'etape1_naif.md'} ({len(e)} prévisions évaluées)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
