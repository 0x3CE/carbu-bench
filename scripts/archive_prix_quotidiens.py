#!/usr/bin/env python3
"""Horodate les instantanés intrajournaliers des prix quotidiens France.

Depuis le 2026-05-26, la source empile plusieurs instantanés par jour, sans
heure. Ce script note l'heure (UTC) à laquelle nous voyons chaque instantané
pour la première fois. On sait ainsi ce qui était connu avant 05:00 UTC.

Règles :
- seuls les jours récents (FENETRE_JOURS) sont relevés : l'historique ancien
  reste dans la source, qu'on ne recopie pas ;
- un instantané est identifié par (date, carburant, rang), le rang étant son
  ordre dans la journée selon la source ;
- `instantanes.csv` ne fait que grandir. Un instantané déjà vu dont les
  valeurs changent n'est pas réécrit : le changement va dans `revisions.csv` ;
- chaque tentative, réussie ou non, ajoute une ligne à `manifeste.csv`. Un
  téléchargement raté laisse donc une trace, et les instantanés manqués
  seront vus (et datés) au passage suivant : plus tard, jamais plus tôt.

Source : prix moyens quotidiens France, Licence Ouverte, data.gouv.fr.
Aucune dépendance hors bibliothèque standard.
"""
import csv
import hashlib
import io
import os
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

URL = os.environ.get(
    "PRIX_URL",
    "https://www.data.gouv.fr/api/1/datasets/r/024ec307-dd27-44a6-a8ee-d4e10043ffe6",
)
DEST = Path(os.environ.get("PRIX_DEST", "data/prix_quotidiens"))
FENETRE_JOURS = int(os.environ.get("PRIX_FENETRE_JOURS", "3"))
ESSAIS = int(os.environ.get("PRIX_ESSAIS", "3"))

COLONNES_SOURCE = ["date", "carburant", "prix_moyen", "prix_min", "prix_max", "nb_stations"]
VALEURS = COLONNES_SOURCE[2:]
INSTANTANES = ["date", "carburant", "rang", *VALEURS, "vu_le_utc"]
REVISIONS = ["date", "carburant", "rang", "champ", "avant", "apres", "vu_le_utc"]
MANIFESTE = ["tentative_utc", "statut", "octets", "sha256", "derniere_date",
             "nouveaux", "revises", "detail"]


def telecharger(url: str, essais: int = ESSAIS) -> bytes:
    for n in range(1, essais + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "carbu-bench/1.0"})
            with urllib.request.urlopen(req, timeout=60) as rep:
                return rep.read()
        except OSError as err:
            if n == essais:
                raise
            print(f"essai {n} raté ({err}), nouvelle tentative", file=sys.stderr)
            time.sleep(5 * n)
    raise RuntimeError("inatteignable")


def lire_source(brut: bytes) -> list[dict]:
    """Lignes de la source, chacune avec son rang dans la journée."""
    lecteur = csv.DictReader(io.StringIO(brut.decode("utf-8-sig")))
    if lecteur.fieldnames != COLONNES_SOURCE:
        raise ValueError(f"colonnes {lecteur.fieldnames}, attendu {COLONNES_SOURCE}")
    lignes, rangs, precedente = [], {}, ""
    for l in lecteur:
        date.fromisoformat(l["date"])  # lève ValueError si illisible
        if l["date"] < precedente:
            raise ValueError(f"dates non triées ({l['date']} après {precedente})")
        precedente = l["date"]
        cle = (l["date"], l["carburant"])
        l["rang"] = str(rangs.get(cle, 0))
        rangs[cle] = rangs.get(cle, 0) + 1
        lignes.append(l)
    if not lignes:
        raise ValueError("fichier vide")
    return lignes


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
        w = csv.DictWriter(f, fieldnames=entete, extrasaction="ignore")
        if nouveau:
            w.writeheader()
        w.writerows(lignes)


def main() -> int:
    maintenant = datetime.now(timezone.utc)
    horodatage = maintenant.isoformat(timespec="seconds")
    trace = {"tentative_utc": horodatage, "octets": "", "sha256": "", "derniere_date": "",
             "nouveaux": 0, "revises": 0, "detail": ""}

    try:
        brut = telecharger(URL)
    except OSError as err:
        ajouter(DEST / "manifeste.csv", MANIFESTE, [{**trace, "statut": "echec_telechargement",
                                                     "detail": str(err)[:200]}])
        print(f"TÉLÉCHARGEMENT IMPOSSIBLE : {err}", file=sys.stderr)
        return 1

    # Heure prise APRÈS la réception : un instantané ne doit jamais être daté trop tôt
    maintenant = datetime.now(timezone.utc)
    horodatage = maintenant.isoformat(timespec="seconds")
    sha = hashlib.sha256(brut).hexdigest()
    trace.update(octets=len(brut), sha256=sha)
    try:
        source = lire_source(brut)
    except (ValueError, KeyError) as err:
        rejet = DEST / "rejets" / f"{maintenant:%Y-%m-%dT%H%M}_{sha[:8]}.csv"
        rejet.parent.mkdir(parents=True, exist_ok=True)
        rejet.write_bytes(brut)
        ajouter(DEST / "manifeste.csv", MANIFESTE, [{**trace, "statut": "format_inattendu",
                                                     "detail": str(err)[:200]}])
        print(f"FORMAT INATTENDU : {err}. Brut sauvé dans {rejet}", file=sys.stderr)
        return 1

    debut = (maintenant.date() - timedelta(days=FENETRE_JOURS)).isoformat()
    recents = [l for l in source if l["date"] >= debut]

    deja_vus = {(i["date"], i["carburant"], i["rang"]): i
                for i in lire_csv(DEST / "instantanes.csv")}
    # Une révision déjà notée devient la référence : on ne la renote pas à chaque passage
    for r in lire_csv(DEST / "revisions.csv"):
        cle = (r["date"], r["carburant"], r["rang"])
        if cle in deja_vus:
            deja_vus[cle] = {**deja_vus[cle], r["champ"]: r["apres"]}
    nouveaux, revisions = [], []
    for l in recents:
        cle = (l["date"], l["carburant"], l["rang"])
        ancien = deja_vus.get(cle)
        if ancien is None:
            nouveaux.append({**l, "vu_le_utc": horodatage})
            continue
        for champ in VALEURS:
            if ancien[champ] != l[champ]:
                revisions.append({"date": l["date"], "carburant": l["carburant"],
                                  "rang": l["rang"], "champ": champ, "avant": ancien[champ],
                                  "apres": l[champ], "vu_le_utc": horodatage})

    ajouter(DEST / "instantanes.csv", INSTANTANES, nouveaux)
    ajouter(DEST / "revisions.csv", REVISIONS, revisions)
    trace.update(statut="ok", derniere_date=source[-1]["date"],
                 nouveaux=len(nouveaux), revises=len(revisions))
    ajouter(DEST / "manifeste.csv", MANIFESTE, [trace])

    print(f"{horodatage} : {len(nouveaux)} nouveaux instantanés, {len(revisions)} révisions, "
          f"dernière date {source[-1]['date']}")
    if revisions:
        print(f"ATTENTION : {len(revisions)} valeurs déjà vues ont changé, voir revisions.csv",
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
