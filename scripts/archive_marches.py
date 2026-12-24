#!/usr/bin/env python3
"""Horodate les cotations de marché (EIA via FRED, EUR/USD de la BCE).

Les deux sources datent leurs valeurs (date de valeur) mais pas leur
publication. Ce script note l'heure UTC où chaque valeur apparaît pour la
première fois : on mesure ainsi le délai réel de publication, et le backtest
peut l'appliquer.

Mêmes règles que scripts/archive_prix_quotidiens.py :
- `observations.csv` ne fait que grandir ; une valeur déjà vue qui change va
  dans `revisions.csv` ;
- chaque tentative, par source, ajoute une ligne à `manifeste.csv`, même ratée ;
- une source en échec n'empêche pas de relever l'autre.
Seules les dates de valeur récentes (FENETRE_JOURS) sont relevées.

Aucune dépendance hors bibliothèque standard.
"""
import csv
import hashlib
import io
import os
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEST = Path(os.environ.get("MARCHES_DEST", "data/marches"))
FENETRE_JOURS = int(os.environ.get("MARCHES_FENETRE_JOURS", "30"))
ESSAIS = int(os.environ.get("MARCHES_ESSAIS", "3"))
# FRED : on ne demande que la fenêtre utile (cosd = date de début), pas 40 ans d'historique
DEBUT_FRED = (datetime.now(timezone.utc) - timedelta(days=FENETRE_JOURS)).strftime("%Y-%m-%d")
SOURCES = {
    "fred": os.environ.get(
        "MARCHES_URL_FRED",
        "https://fred.stlouisfed.org/graph/fredgraph.csv"
        f"?id=DCOILBRENTEU,DDFUELNYH,DGASNYH&cosd={DEBUT_FRED}"),
    "bce": os.environ.get(
        "MARCHES_URL_BCE",
        "https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?format=csvdata"),
}
OBSERVATIONS = ["source", "serie", "date_valeur", "valeur", "vu_le_utc"]
REVISIONS = ["source", "serie", "date_valeur", "avant", "apres", "vu_le_utc"]
MANIFESTE = ["tentative_utc", "source", "statut", "octets", "sha256", "derniere_date",
             "nouveaux", "revises", "detail"]


def telecharger(url: str) -> bytes:
    for n in range(1, ESSAIS + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "carbu-bench/1.0"})
            with urllib.request.urlopen(req, timeout=60) as rep:
                return rep.read()
        except OSError as err:
            if n == ESSAIS:
                raise
            print(f"essai {n} raté ({err}), nouvelle tentative", file=sys.stderr)
            time.sleep(5 * n)
    raise RuntimeError("inatteignable")


def lire_fred(brut: bytes) -> list[tuple[str, str, str]]:
    """(série, date, valeur) ; les cases vides ou « . » sont des jours sans cotation."""
    lecteur = csv.reader(io.StringIO(brut.decode("utf-8-sig")))
    entete = next(lecteur)
    if entete[:1] != ["observation_date"] or len(entete) < 2:
        raise ValueError(f"en-tête FRED inattendu : {entete}")
    sortie = []
    for ligne in lecteur:
        datetime.strptime(ligne[0], "%Y-%m-%d")
        for serie, valeur in zip(entete[1:], ligne[1:]):
            if valeur not in ("", "."):
                float(valeur)
                sortie.append((serie, ligne[0], valeur))
    return sortie


def lire_bce(brut: bytes) -> list[tuple[str, str, str]]:
    lecteur = csv.DictReader(io.StringIO(brut.decode("utf-8-sig")))
    if not {"KEY", "TIME_PERIOD", "OBS_VALUE"} <= set(lecteur.fieldnames or []):
        raise ValueError(f"en-tête BCE inattendu : {lecteur.fieldnames}")
    sortie = []
    for l in lecteur:
        datetime.strptime(l["TIME_PERIOD"], "%Y-%m-%d")
        if l["OBS_VALUE"]:
            float(l["OBS_VALUE"])
            sortie.append((l["KEY"], l["TIME_PERIOD"], l["OBS_VALUE"]))
    return sortie


LECTEURS = {"fred": lire_fred, "bce": lire_bce}


def lire_csv(chemin: Path) -> list[dict]:
    if not chemin.exists():
        return []
    with chemin.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ajouter(chemin: Path, entete: list[str], lignes: list[dict]) -> None:
    if not lignes:
        return
    chemin.parent.mkdir(parents=True, exist_ok=True)
    nouveau = not chemin.exists()
    with chemin.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=entete)
        if nouveau:
            w.writeheader()
        w.writerows(lignes)


def relever(source: str, url: str, deja_vus: dict) -> tuple[bool, list, list, dict]:
    tentative = datetime.now(timezone.utc).isoformat(timespec="seconds")
    trace = {"tentative_utc": tentative, "source": source, "octets": "", "sha256": "",
             "derniere_date": "", "nouveaux": 0, "revises": 0, "detail": ""}
    try:
        brut = telecharger(url)
    except OSError as err:
        print(f"{source} : TÉLÉCHARGEMENT IMPOSSIBLE : {err}", file=sys.stderr)
        return False, [], [], {**trace, "statut": "echec_telechargement", "detail": str(err)[:200]}
    # Heure prise APRÈS la réception : une valeur ne doit jamais être datée trop tôt
    maintenant = datetime.now(timezone.utc)
    horodatage = maintenant.isoformat(timespec="seconds")
    sha = hashlib.sha256(brut).hexdigest()
    trace.update(octets=len(brut), sha256=sha)
    try:
        valeurs = LECTEURS[source](brut)
        if not valeurs:
            raise ValueError("aucune valeur")
    except (ValueError, KeyError, IndexError) as err:
        rejet = DEST / "rejets" / f"{source}_{maintenant:%Y-%m-%dT%H%M}_{sha[:8]}.csv"
        rejet.parent.mkdir(parents=True, exist_ok=True)
        rejet.write_bytes(brut)
        print(f"{source} : FORMAT INATTENDU : {err}. Brut sauvé dans {rejet}", file=sys.stderr)
        return False, [], [], {**trace, "statut": "format_inattendu", "detail": str(err)[:200]}

    debut = (maintenant.date() - timedelta(days=FENETRE_JOURS)).isoformat()
    nouveaux, revisions = [], []
    for serie, jour, valeur in valeurs:
        if jour < debut:
            continue
        ancien = deja_vus.get((source, serie, jour))
        if ancien is None:
            nouveaux.append({"source": source, "serie": serie, "date_valeur": jour,
                             "valeur": valeur, "vu_le_utc": horodatage})
        elif float(ancien) != float(valeur):
            revisions.append({"source": source, "serie": serie, "date_valeur": jour,
                              "avant": ancien, "apres": valeur, "vu_le_utc": horodatage})
    trace.update(statut="ok", derniere_date=max(v[1] for v in valeurs),
                 nouveaux=len(nouveaux), revises=len(revisions))
    print(f"{source} : {len(nouveaux)} nouvelles valeurs, {len(revisions)} révisions, "
          f"dernière date {trace['derniere_date']}")
    return True, nouveaux, revisions, trace


def main() -> int:
    deja_vus = {(o["source"], o["serie"], o["date_valeur"]): o["valeur"]
                for o in lire_csv(DEST / "observations.csv")}
    # Une révision devient la valeur de référence pour les passages suivants
    for r in lire_csv(DEST / "revisions.csv"):
        deja_vus[(r["source"], r["serie"], r["date_valeur"])] = r["apres"]

    tout_ok = True
    for source, url in SOURCES.items():
        ok, nouveaux, revisions, trace = relever(source, url, deja_vus)
        tout_ok &= ok
        ajouter(DEST / "observations.csv", OBSERVATIONS, nouveaux)
        ajouter(DEST / "revisions.csv", REVISIONS, revisions)
        ajouter(DEST / "manifeste.csv", MANIFESTE, [trace])
        if revisions:
            print(f"ATTENTION : {source}, {len(revisions)} valeurs révisées", file=sys.stderr)
    return 0 if tout_ok else 1


if __name__ == "__main__":
    sys.exit(main())
