#!/usr/bin/env python3
"""Prépare docs/donnees.json, lu par le site (docs/js/donnees.js).

Prend la dernière prévision publiée dans data/nous/. S'il n'y en a aucune,
calcule un essai avec data/brut (option --local), signalé comme tel sur la page.
Usage : python3 scripts/page.py [--local]
"""
from __future__ import annotations

import io
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE), str(RACINE / "scripts")]

import carbu  # noqa: E402,F401  (avant NumPy)
import pandas as pd  # noqa: E402

import archive_prix_quotidiens as ap  # noqa: E402
import duel  # noqa: E402
import publier  # noqa: E402
from carbu.prix_quotidiens import lire_brut, serie_quotidienne  # noqa: E402

HISTORIQUE = 365  # jours affichés au plus


def fiabilite(chemin: Path) -> list[dict]:
    """Lignes « annoncé contre observé » de resultats/etape4_melange.md."""
    motif = r"\| (baisse|stable|hausse) \| (\d+)-(\d+) % \| (\d+) % \| (\d+) % \| (\d+) \|"
    return [{"issue": i, "annonce": int(a), "observe": int(o), "n": int(n)}
            for i, _, _, a, o, n in re.findall(motif, chemin.read_text(encoding="utf-8"))]


def precision(chemin: Path) -> dict:
    """MAE (c/L) du modèle et du « prix inchangé » par horizon, toutes années de resultats/etape4_melange.csv."""
    d = pd.read_csv(chemin)
    d["modele"], d["naif"] = d["mae_modele_c"] * d["n"], d["mae_naif_c"] * d["n"]
    s = d.groupby(["carburant", "horizon"])[["modele", "naif", "n"]].sum()
    return {c: [{"h": int(h), "modele": round(r.modele / r.n, 2), "naif": round(r.naif / r.n, 2)}
                for h, r in s.loc[c].iterrows()] for c in duel.JUGES}


def suivi(donnees: Path) -> dict:
    """Nos prévisions à J+7 arrivées à échéance : nombre et erreur moyenne (c/L)."""
    chiffrex, prix = duel.lire_chiffrex(donnees / "chiffrex" / "national")
    nous = duel.lire_nous(donnees / "nous")
    e = duel.comparer(chiffrex, prix, nous) if len(nous) else pd.DataFrame()
    etat = {}
    for c in duel.JUGES:
        x = e[(e.carburant == c) & (e.horizon == 7)] if len(e) else e
        etat[c] = {"jours": len(x)}
        if len(x):
            etat[c]["erreur"] = round(float(x["abs_" + duel.JUGEE].mean()), 2)
    return etat


def construire(prev: pd.DataFrame, prix: pd.DataFrame, donnees: Path, officielle: bool) -> dict:
    j = pd.Timestamp(prev["date_prevision"].iloc[0])
    sortie = {"genere_le_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "date_prevision": f"{j:%Y-%m-%d}", "officielle": officielle, "carburants": {},
              "suivi": suivi(donnees), "fiabilite": fiabilite(RACINE / "resultats" / "etape4_melange.md"),
              "precision": precision(RACINE / "resultats" / "etape4_melange.csv")}
    for c in duel.JUGES:
        passe = prix[c].dropna()[:j - pd.Timedelta(days=1)].tail(HISTORIQUE)
        p = prev[(prev.carburant == c) & (prev.modele == duel.JUGEE)].sort_values("horizon")
        sortie["carburants"][c] = {
            "historique": [[f"{d:%Y-%m-%d}", round(float(v), 4)] for d, v in passe.items()],
            "previsions": [{
                "h": int(r.horizon), "date": r.date_cible, "variation_c": round(r.variation_predite_c, 2),
                "bas_c": round(r.q10_c, 2), "haut_c": round(r.q90_c, 2),
                "p_baisse": round(r.p_baisse, 3), "p_stable": round(r.p_stable, 3), "p_hausse": round(r.p_hausse, 3),
            } for r in p.itertuples()]}
    return sortie


def main(argv: list[str]) -> int:
    local = "--local" in argv
    donnees = Path(os.environ.get("DUEL_DATA", RACINE / "data"))
    sortie = Path(os.environ.get("PAGE_SORTIE", RACINE / "docs" / "donnees.json"))
    fichiers = sorted((donnees / "nous").glob("*.csv"))
    if fichiers:
        prev = pd.read_csv(fichiers[-1])
        source = RACINE / "data" / "brut" / "prix_quotidiens.csv" if local else io.BytesIO(ap.telecharger(ap.URL))
        prix = serie_quotidienne(lire_brut(source), "moyenne")
    elif local:
        prix, gros = publier.charger(True)
        prev = publier.prevision_du_jour(prix, gros, pd.Timestamp(datetime.now(timezone.utc).date()))
    else:
        print("aucune prévision publiée : page inchangée")
        return 0
    d = construire(prev, prix, donnees, bool(fichiers))
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{sortie.name} : prévision du {d['date_prevision']}, {'officielle' if d['officielle'] else 'essai'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
