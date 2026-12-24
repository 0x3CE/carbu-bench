#!/usr/bin/env python3
"""Horodate les cotations de marché (API de l'EIA, EUR/USD de la BCE).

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

L'API de l'EIA demande une clé gratuite, lue dans la variable EIA_API_KEY
(secret GitHub). Le dépôt est public : la clé est masquée dans tout ce que le
script écrit. FRED, qui republie ces séries, ne répond pas à GitHub Actions.

Aucune dépendance hors bibliothèque standard.
"""
import csv
import hashlib
import io
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEST = Path(os.environ.get("MARCHES_DEST", "data/marches"))
FENETRE_JOURS = int(os.environ.get("MARCHES_FENETRE_JOURS", "30"))
ESSAIS = int(os.environ.get("MARCHES_ESSAIS", "3"))
CLE_EIA = os.environ.get("EIA_API_KEY", "").strip()
SERIES_EIA = [
    "RBRTE",                        # Brent, $/baril
    "EER_EPD2DXL0_PF4_Y35NY_DPG",   # gazole ULSD, port de New York, $/gallon
    "EER_EPMRU_PF4_Y35NY_DPG",      # essence ordinaire, port de New York, $/gallon
]


def url_eia(jours: int = FENETRE_JOURS, jusqua: int = 0) -> str:
    """URL de l'API v2, de J−jours à J−jusqua (5000 valeurs au plus par appel). Vide si la clé manque."""
    if not CLE_EIA:
        return ""
    debut = (datetime.now(timezone.utc) - timedelta(days=jours)).strftime("%Y-%m-%d")
    params = [("api_key", CLE_EIA), ("frequency", "daily"), ("data[0]", "value"), ("start", debut),
              ("sort[0][column]", "period"), ("sort[0][direction]", "asc"), ("length", "5000")]
    if jusqua:
        params.append(("end", (datetime.now(timezone.utc) - timedelta(days=jusqua)).strftime("%Y-%m-%d")))
    params += [("facets[series][]", s) for s in SERIES_EIA]
    return "https://api.eia.gov/v2/petroleum/pri/spt/data/?" + urllib.parse.urlencode(params)


def motif(err: OSError) -> str:
    """Message d'erreur, avec l'explication du serveur s'il en donne une (403, 429…)."""
    texte = str(err)
    if isinstance(err, urllib.error.HTTPError):
        try:
            texte += " | " + " ".join(err.read(2000).decode("utf-8", "replace").split())
        except OSError:
            pass
    return texte


def masquer(texte: str) -> str:
    return texte.replace(CLE_EIA, "***") if CLE_EIA else texte


SOURCES = {
    "eia": os.environ.get("MARCHES_URL_EIA") or url_eia(),
    "bce": os.environ.get(
        "MARCHES_URL_BCE",
        "https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?format=csvdata"),
}
# Le pare-feu de l'EIA répond 403 à « carbu-bench/1.0 » (constaté le 2026-12-24) :
# pour cette source, on garde le nom par défaut de Python.
ENTETES = {"eia": {}, "bce": {"User-Agent": "carbu-bench/1.0"}}
OBSERVATIONS = ["source", "serie", "date_valeur", "valeur", "vu_le_utc"]
REVISIONS = ["source", "serie", "date_valeur", "avant", "apres", "vu_le_utc"]
MANIFESTE = ["tentative_utc", "source", "statut", "octets", "sha256", "derniere_date",
             "nouveaux", "revises", "detail"]


def telecharger(url: str, entetes: dict) -> bytes:
    for n in range(1, ESSAIS + 1):
        try:
            req = urllib.request.Request(url, headers=entetes)
            with urllib.request.urlopen(req, timeout=60) as rep:
                return rep.read()
        except OSError as err:
            if n == ESSAIS:
                raise
            print(masquer(f"essai {n} raté ({err}), nouvelle tentative"), file=sys.stderr)
            time.sleep(5 * n)
    raise RuntimeError("inatteignable")


def lire_eia(brut: bytes) -> list[tuple[str, str, str]]:
    """(série, date, valeur) ; l'API renvoie les valeurs en texte, null si absentes."""
    reponse = json.loads(brut)
    if not isinstance(reponse, dict) or "data" not in (reponse.get("response") or {}):
        raise ValueError(f"réponse EIA inattendue : {str(reponse)[:150]}")
    sortie = []
    for l in reponse["response"]["data"]:
        datetime.strptime(l["period"], "%Y-%m-%d")
        if l["value"] not in (None, ""):
            float(l["value"])
            sortie.append((l["series"], l["period"], str(l["value"])))
    absentes = set(SERIES_EIA) - {s for s, _, _ in sortie}
    if absentes:
        raise ValueError(f"séries EIA absentes : {sorted(absentes)}")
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


LECTEURS = {"eia": lire_eia, "bce": lire_bce}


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
    if not url:
        print(f"{source} : CLÉ ABSENTE, définir EIA_API_KEY", file=sys.stderr)
        return False, [], [], {**trace, "statut": "cle_absente", "detail": "EIA_API_KEY non définie"}
    try:
        brut = telecharger(url, ENTETES[source])
    except OSError as err:
        detail = masquer(motif(err))[:300]
        print(f"{source} : TÉLÉCHARGEMENT IMPOSSIBLE : {detail}", file=sys.stderr)
        return False, [], [], {**trace, "statut": "echec_telechargement", "detail": detail}
    # Heure prise APRÈS la réception : une valeur ne doit jamais être datée trop tôt
    maintenant = datetime.now(timezone.utc)
    horodatage = maintenant.isoformat(timespec="seconds")
    sha = hashlib.sha256(brut).hexdigest()
    trace.update(octets=len(brut), sha256=sha)
    try:
        valeurs = LECTEURS[source](brut)
        if not valeurs:
            raise ValueError("aucune valeur")
    except (ValueError, KeyError, TypeError) as err:
        rejet = DEST / "rejets" / f"{source}_{maintenant:%Y-%m-%dT%H%M}_{sha[:8]}.txt"
        rejet.parent.mkdir(parents=True, exist_ok=True)
        rejet.write_bytes(brut.replace(CLE_EIA.encode(), b"***") if CLE_EIA else brut)
        print(masquer(f"{source} : FORMAT INATTENDU : {err}. Brut sauvé dans {rejet}"), file=sys.stderr)
        return False, [], [], {**trace, "statut": "format_inattendu", "detail": masquer(str(err))[:200]}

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
