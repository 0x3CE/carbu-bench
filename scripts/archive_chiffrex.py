#!/usr/bin/env python3
"""Archive chaque jour les prévisions nationales publiées par Chiffrex.

Chiffrex remplace son fichier chaque matin sans archive visible : sans cette
copie, aucune comparaison n'est possible après coup.

Règles :
- un fichier archivé n'est jamais écrasé ;
- une republication le même jour est gardée à part (suffixe = hash) ;
- si le format change, le brut est sauvé dans rejets/ et le script échoue,
  pour que l'alerte GitHub parte sans perdre la journée.

Source : Chiffrex, data.gouv.fr, licence CC BY (attribution obligatoire).
Aucune dépendance hors bibliothèque standard.
"""
import csv
import hashlib
import io
import os
import sys
import time
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

URL = os.environ.get(
    "CHIFFREX_URL",
    "https://www.data.gouv.fr/api/1/datasets/r/f2b868f5-feb8-4fc7-9735-a4f9632b7e98",
)
DEST = Path(os.environ.get("CHIFFREX_DEST", "data/chiffrex/national"))
COLONNES = {
    "date_calcul", "date_cible", "type_carburant",
    "prix_actuel", "prix_predit", "horizon_jours",
}
MANIFESTE = ["telecharge_le_utc", "date_calcul", "lignes", "octets", "sha256", "fichier"]


def telecharger(url: str, essais: int = 3) -> bytes:
    for n in range(1, essais + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "carbu-bench/1.0"})
            with urllib.request.urlopen(req, timeout=30) as rep:
                return rep.read()
        except OSError as err:
            if n == essais:
                raise
            print(f"essai {n} raté ({err}), nouvelle tentative", file=sys.stderr)
            time.sleep(5 * n)
    raise RuntimeError("inatteignable")


def lire(brut: bytes) -> list[dict]:
    texte = brut.decode("utf-8-sig")
    entete = texte.split("\n", 1)[0]
    sep = ";" if entete.count(";") > entete.count(",") else ","
    lignes = list(csv.DictReader(io.StringIO(texte), delimiter=sep))
    if not lignes:
        raise ValueError("fichier vide")
    manquantes = COLONNES - set(lignes[0])
    if manquantes:
        raise ValueError(f"colonnes manquantes : {sorted(manquantes)}")
    return lignes


def main() -> int:
    brut = telecharger(URL)
    sha = hashlib.sha256(brut).hexdigest()
    maintenant = datetime.now(timezone.utc)

    try:
        lignes = lire(brut)
        # Lève ValueError si la date n'est pas au format AAAA-MM-JJ
        jour = max(date.fromisoformat(l["date_calcul"][:10]) for l in lignes)
    except (ValueError, TypeError) as err:
        rejet = DEST.parent / "rejets" / f"{maintenant:%Y-%m-%d}_{sha[:8]}.csv"
        rejet.parent.mkdir(parents=True, exist_ok=True)
        rejet.write_bytes(brut)
        print(f"FORMAT INATTENDU : {err}. Brut sauvé dans {rejet}", file=sys.stderr)
        return 1

    DEST.mkdir(parents=True, exist_ok=True)
    for existant in DEST.glob(f"{jour}*.csv"):
        if hashlib.sha256(existant.read_bytes()).hexdigest() == sha:
            print(f"{jour} : déjà archivé")
            return 0

    cible = DEST / f"{jour}.csv"
    if cible.exists():
        cible = DEST / f"{jour}_{sha[:8]}.csv"
    cible.write_bytes(brut)

    manifeste = DEST.parent / "manifeste.csv"
    nouveau = not manifeste.exists()
    with manifeste.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if nouveau:
            w.writerow(MANIFESTE)
        w.writerow([maintenant.isoformat(timespec="seconds"), jour, len(lignes),
                    len(brut), sha, cible.name])

    if jour != maintenant.date():
        print(f"ATTENTION : date_calcul = {jour}, pas aujourd'hui", file=sys.stderr)
    print(f"{jour} : {len(lignes)} lignes -> {cible}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
