#!/usr/bin/env python3
"""Suivi du duel : nous contre Chiffrex contre le naïf (règles dans CLAUDE.md).

- Vérité : `prix_actuel` publié par Chiffrex à la date cible.
- On compare des variations depuis le `prix_actuel` de Chiffrex au jour J.
- Tous les concurrents sont jugés sur les mêmes jours : ceux où chacun a publié
  et où la vérité est connue. Les jours manquants sont comptés et affichés.
- Seule la version JUGEE compte pour la victoire. Les p ne sont affichées qu'au
  bout de 12 semaines, pour ne pas conclure trop tôt.
Usage : python3 scripts/duel.py     Écrit resultats/duel.md
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

import carbu  # noqa: E402,F401  (avant NumPy)
import pandas as pd  # noqa: E402

from carbu.evaluation import diebold_mariano  # noqa: E402
from carbu.experts import VERSION  # noqa: E402
from carbu.modele_ecm import VERSIONS  # noqa: E402
from carbu.probabilites import rps  # noqa: E402

JUGEE = VERSION  # melange-v1
MODELES = [JUGEE, *VERSIONS]
JUGES = ["gazole", "e10"]
PROVISOIRE, DEFINITIF = 12 * 7, 26 * 7  # jours comparés
CLE = ["origine", "carburant", "horizon"]


def lire_chiffrex(dossier: Path) -> tuple[pd.DataFrame, pd.Series]:
    """(prévisions en variation c/L, prix_actuel en c/L). Première publication de chaque jour seulement."""
    fichiers = [f for f in sorted(dossier.glob("*.csv")) if re.fullmatch(r"\d{4}-\d\d-\d\d", f.stem)]
    if not fichiers:
        raise RuntimeError("aucune archive Chiffrex")
    d = pd.concat([pd.read_csv(f, sep=None, engine="python") for f in fichiers], ignore_index=True)
    d = d[d["type_carburant"].isin(JUGES)].rename(columns={"type_carburant": "carburant", "horizon_jours": "horizon"})
    d["origine"] = pd.to_datetime(d["date_calcul"].astype(str).str[:10])
    d["chiffrex"] = (d["prix_predit"] - d["prix_actuel"]) * 100
    prix = d.drop_duplicates(["origine", "carburant"]).set_index(["origine", "carburant"])["prix_actuel"] * 100
    return d.drop_duplicates(CLE)[CLE + ["chiffrex"]], prix


def lire_nous(dossier: Path) -> pd.DataFrame:
    fichiers = sorted(dossier.glob("*.csv"))
    if not fichiers:
        return pd.DataFrame(columns=[*CLE, "modele", "variation_predite_c", "p_baisse", "p_hausse"])
    d = pd.concat([pd.read_csv(f) for f in fichiers], ignore_index=True)
    publie = pd.to_datetime(d["publie_le_utc"], utc=True)
    d["origine"] = pd.to_datetime(d["date_prevision"])
    limite = d["origine"].dt.tz_localize("UTC") + pd.Timedelta(hours=5)
    return d[publie < limite]


def comparer(chiffrex: pd.DataFrame, prix: pd.Series, nous: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par (origine, carburant, horizon) jugeable, avec l'erreur absolue de chacun."""
    larges = nous.pivot(index=CLE, columns="modele", values="variation_predite_c")
    e = chiffrex.join(larges, on=CLE, how="inner")
    e["cible"] = e["origine"] + pd.to_timedelta(e["horizon"], unit="D")
    e = e.join(prix.rename("depart"), on=["origine", "carburant"])
    e = e.join(prix.rename("arrivee").rename_axis(["cible", "carburant"]), on=["cible", "carburant"])
    e["naif"] = 0.0
    e["variation_realisee_c"] = e["arrivee"] - e["depart"]
    noms = ["naif", "chiffrex", *[v for v in MODELES if v in e]]
    e = e.dropna(subset=["variation_realisee_c", *noms]).copy()
    for nom in noms:
        e["abs_" + nom] = (e["variation_realisee_c"] - e[nom]).abs()
    return e.sort_values(CLE)


def verdict(x: pd.DataFrame, h: int = 7) -> str:
    """Verdict pour un carburant à l'horizon jugé."""
    n = x["origine"].nunique()
    if n < PROVISOIRE:
        return f"en cours ({n} jours sur {PROVISOIRE} avant le verdict provisoire)"
    etat = "définitif" if n >= DEFINITIF else "provisoire"
    tests = {a: diebold_mariano(x["abs_" + JUGEE], x["abs_" + a], h) for a in ("naif", "chiffrex")}
    gagne = all(t["stat"] < 0 and t["p"] < 0.05 for t in tests.values())
    detail = ", ".join(f"{a} p = {t['p']:.3f}" for a, t in tests.items())
    return f"**{'VICTOIRE' if gagne else 'pas de victoire'}** ({etat}, {n} jours ; {detail})"


def rapport(e: pd.DataFrame, nous: pd.DataFrame, chiffrex: pd.DataFrame) -> str:
    md = ["# Duel : nous contre Chiffrex contre le naïf", "",
          "MAE en c/L, sur les jours où tout le monde a publié et où la vérité est connue. Plus bas = mieux.",
          f"Seule la version `{JUGEE}` compte pour la victoire. Prévisions Chiffrex : CC BY, data.gouv.fr.", ""]
    debut = nous["origine"].min()
    if pd.notna(debut):
        jours = pd.date_range(debut, max(nous["origine"].max(), chiffrex["origine"].max()))
        for nom, d in (("nous", nous), ("Chiffrex", chiffrex)):
            trous = jours.difference(d["origine"])
            liste = ", ".join(f"{t:%Y-%m-%d}" for t in trous[-5:])
            md.append(f"- Jours manquants, {nom} : {len(trous)}{f' (derniers : {liste})' if len(trous) else ''}")
        md.append("")
    if e.empty:
        return "\n".join(md + ["Aucune prévision jugeable pour l'instant : il faut attendre la première date cible.", ""])
    noms = [c[4:] for c in e if c.startswith("abs_")]
    md += ["## Verdict à J+7", ""]
    md += [f"- **{c}** : {verdict(e[(e.carburant == c) & (e.horizon == 7)])}" for c in JUGES]
    md += ["", "## MAE par horizon", "", "| Carburant | Horizon | Jours | " + " | ".join(noms) + " |",
           "|" + "---|" * (3 + len(noms))]
    for (c, h), x in e.groupby(["carburant", "horizon"]):
        maes = {n: x["abs_" + n].mean() for n in noms}
        bas = min(maes.values())
        md.append(f"| {c} | J+{h} | {x.origine.nunique()} | "
                  + " | ".join(f"**{v:.2f}**" if v == bas else f"{v:.2f}" for v in maes.values()) + " |")
    p = nous.merge(e[CLE + ["variation_realisee_c"]], on=CLE)
    p = p[p.horizon == 7]
    if len(p):
        p["rps"] = rps(p)
        md += ["", "## Probabilités à J+7 (RPS, plus bas = mieux)", "", "| Version | " + " | ".join(JUGES) + " |",
               "|---|---|---|"]
        t = p.pivot_table(index="modele", columns="carburant", values="rps")
        md += [f"| {v} | " + " | ".join(f"{t.at[v, c]:.3f}" for c in JUGES) + " |" for v in t.index]
    return "\n".join(md) + "\n"


def main() -> int:
    donnees = Path(os.environ.get("DUEL_DATA", RACINE / "data"))
    sortie = Path(os.environ.get("DUEL_SORTIE", RACINE / "resultats" / "duel.md"))
    chiffrex, prix = lire_chiffrex(donnees / "chiffrex" / "national")
    nous = lire_nous(donnees / "nous")
    texte = rapport(comparer(chiffrex, prix, nous) if len(nous) else pd.DataFrame(), nous, chiffrex)
    sortie.write_text(texte, encoding="utf-8")
    print(texte)
    return 0


if __name__ == "__main__":
    sys.exit(main())
