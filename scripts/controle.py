#!/usr/bin/env python3
"""Vérifie que les données du jour sont arrivées, complètes et plausibles.

Contrôles : notre prévision, l'archive Chiffrex, les prix à la pompe, les cotations.
Avant 05:00 UTC, la journée n'est pas jouée : on contrôle celle de la veille.

Usage : python3 scripts/controle.py           affiche le rapport ; code 1 s'il y a un problème
        python3 scripts/controle.py --issue   tient à jour une issue GitHub (commande gh) :
            ouverte à la première panne, commentée si la panne change, fermée au retour à la normale.
Bibliothèque standard seule.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import subprocess
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

DONNEES = Path(os.environ.get("CONTROLE_DATA", Path(__file__).resolve().parents[1] / "data"))
HEURE_LIMITE = 5            # UTC, comme publier.py
JUGES = ("gazole", "e10")
MODELES = ("melange-v1", "ecm-v1", "ecm-sym-v1", "sans-gros-v1")
SERIES = ("EXR.D.USD.EUR.SP00.A", "RBRTE", "EER_EPD2DXL0_PF4_Y35NY_DPG", "EER_EPMRU_PF4_Y35NY_DPG")
AGE_POMPE_MAX = 2           # jours ; au-delà de 3, publier.py refuse de prévoir
AGE_MARCHES_MAX = 5         # jours ouvrés : laisse passer Noël et Pâques
PRIX_MIN, PRIX_MAX = 0.80, 3.50   # €/L ; de 0,93 à 2,42 entre 2007 et 2026
SAUT_MAX = 8.0              # c/L en un jour ; dépassé seulement en 2022 (guerre, remises)
TITRE = "Contrôle des données : un problème à regarder"


def lire(chemin: Path) -> list[dict]:
    with chemin.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def nombre(texte: str) -> float:
    v = float(texte)
    if not math.isfinite(v):
        raise ValueError(f"valeur non finie : {texte}")
    return v


def controler_prevision(j: date) -> list[str]:
    chemin = DONNEES / "nous" / f"{j}.csv"
    if not chemin.exists():
        return [f"aucune prévision publiée pour le {j}"]
    lignes, pb = lire(chemin), []
    cles = [(l["modele"], l["carburant"], int(l["horizon"])) for l in lignes]
    attendu = {(m, c, h) for m in MODELES for c in JUGES for h in range(1, 8)}
    if len(cles) != len(attendu) or set(cles) != attendu:
        pb.append(f"prévision du {j} incomplète : {len(set(cles) & attendu)} lignes sur {len(attendu)}")
    limite = datetime(j.year, j.month, j.day, HEURE_LIMITE, tzinfo=timezone.utc)
    if any(datetime.fromisoformat(l["publie_le_utc"]) >= limite for l in lignes):
        pb.append(f"prévision du {j} publiée après 05:00 UTC")
    for l in lignes:
        nombre(l["variation_predite_c"])
        if abs(sum(nombre(l[p]) for p in ("p_baisse", "p_stable", "p_hausse")) - 1) > 0.001:
            pb.append(f"prévision du {j} : des probabilités ne font pas 100 %")
            break
    return pb


def controler_chiffrex(j: date) -> list[str]:
    veille = j - timedelta(days=1)   # celle du jour J arrive dans l'après-midi
    chemin = DONNEES / "chiffrex" / "national" / f"{veille}.csv"
    if not chemin.exists():
        return [f"archive Chiffrex du {veille} absente"]
    lignes, pb = [l for l in lire(chemin) if l["type_carburant"] in JUGES], []
    if {(l["type_carburant"], int(l["horizon_jours"])) for l in lignes} != {(c, h) for c in JUGES for h in range(1, 8)}:
        pb.append(f"archive Chiffrex du {veille} incomplète pour le gazole ou l'E10")
    if any(not PRIX_MIN <= nombre(l[p]) <= PRIX_MAX for l in lignes for p in ("prix_actuel", "prix_predit")):
        pb.append(f"archive Chiffrex du {veille} : prix hors de {PRIX_MIN}-{PRIX_MAX} €/L")
    return pb


def controler_pompe(j: date) -> list[str]:
    valeurs, pb = defaultdict(list), []
    for l in lire(DONNEES / "prix_quotidiens" / "instantanes.csv"):
        if l["carburant"] in JUGES:
            valeurs[l["carburant"], date.fromisoformat(l["date"])].append(nombre(l["prix_moyen"]))
    for c in JUGES:
        serie = {d: sum(v) / len(v) for (carburant, d), v in valeurs.items() if carburant == c}
        if not serie:
            pb.append(f"prix {c} : aucune valeur")
            continue
        dernier = max(serie)
        if (j - dernier).days > AGE_POMPE_MAX:
            pb.append(f"prix {c} : dernière valeur le {dernier}")
        # Seulement les derniers jours : une anomalie ancienne ne doit pas alerter sans fin
        for d in sorted(d for d in serie if (j - d).days <= AGE_POMPE_MAX):
            if not PRIX_MIN <= serie[d] <= PRIX_MAX:
                pb.append(f"prix {c} du {d} hors bornes : {serie[d]:.3f} €/L")
            avant = serie.get(d - timedelta(days=1))
            if avant is not None and abs(serie[d] - avant) * 100 > SAUT_MAX:
                pb.append(f"prix {c} du {d} : saut de {(serie[d] - avant) * 100:+.1f} c/L en un jour, à vérifier")
    return pb


def jours_ouvres(debut: date, fin: date) -> int:
    """Jours de semaine après `debut`, jusqu'à `fin` compris."""
    return sum((debut + timedelta(days=n)).weekday() < 5 for n in range(1, (fin - debut).days + 1))


def controler_marches(j: date) -> list[str]:
    dernier: dict[str, date] = {}
    for l in lire(DONNEES / "marches" / "observations.csv"):
        d = date.fromisoformat(l["date_valeur"])
        dernier[l["serie"]] = max(d, dernier.get(l["serie"], d))
    pb = []
    for s in SERIES:
        if s not in dernier:
            pb.append(f"cotation {s} : aucune valeur")
        elif jours_ouvres(dernier[s], j) > AGE_MARCHES_MAX:
            pb.append(f"cotation {s} : dernière valeur le {dernier[s]}")
    return pb


CONTROLES = {"Notre prévision": controler_prevision, "Chiffrex": controler_chiffrex,
             "Prix à la pompe": controler_pompe, "Cotations": controler_marches}


def controler(maintenant: datetime) -> list[str]:
    j = maintenant.date() - timedelta(days=maintenant.hour < HEURE_LIMITE)
    problemes = []
    for nom, controle in CONTROLES.items():
        try:
            problemes += [f"**{nom}** : {p}" for p in controle(j)]
        except (OSError, ValueError, KeyError, TypeError) as err:   # un fichier cassé est aussi un problème
            problemes.append(f"**{nom}** : fichier illisible ({type(err).__name__} : {err})")
    return problemes


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def tenir_issue(problemes: list[str]) -> str:
    ouvertes = [i for i in json.loads(gh("issue", "list", "--state", "open", "--limit", "200", "--json", "number,title"))
                if i["title"] == TITRE]
    numero = str(ouvertes[0]["number"]) if ouvertes else None
    if not problemes:
        if numero:
            gh("issue", "close", numero, "--comment", "Tout est rentré dans l'ordre.")
            return f"issue {numero} fermée"
        return "rien à signaler"
    # La signature évite de répéter le même message à chaque passage
    signature = "controle:" + hashlib.sha256("\n".join(problemes).encode()).hexdigest()[:12]
    texte = "\n".join([*(f"- {p}" for p in problemes), "", "Cette issue se fermera seule quand tout sera revenu.",
                       "", f"<!-- {signature} -->"])
    if not numero:
        gh("issue", "create", "--title", TITRE, "--body", texte)
        return "issue ouverte"
    if signature in gh("issue", "view", numero, "--json", "body,comments"):
        return f"issue {numero} : déjà signalé"
    gh("issue", "comment", numero, "--body", texte)
    return f"issue {numero} : changement signalé"


def main(argv: list[str]) -> int:
    problemes = controler(datetime.now(timezone.utc))
    print("\n".join(f"- {p}" for p in problemes) or "Tout est là.")
    if "--issue" in argv:
        print(tenir_issue(problemes))
        return 0
    return 1 if problemes else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
