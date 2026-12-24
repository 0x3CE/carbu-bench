"""Tests de plomberie de scripts/archive_chiffrex.py, sans réseau.

Le script est lancé en sous-processus, avec CHIFFREX_URL pointant sur un
fichier local (file://) et CHIFFREX_DEST dans un dossier temporaire.
"""
import csv
import subprocess
import sys
from datetime import date
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "archive_chiffrex.py"
AUJ = date.today().isoformat()

ENTETE = "date_calcul;date_cible;type_carburant;prix_actuel;prix_predit;horizon_jours\n"


def csv_chiffrex(jour: str = AUJ, prix: str = "1.789") -> bytes:
    return (ENTETE + f"{jour};2026-12-31;Gazole;1.750;{prix};7\n").encode()


def lancer(tmp: Path, contenu: bytes):
    source = tmp / "source.csv"
    source.write_bytes(contenu)
    dest = tmp / "data" / "chiffrex" / "national"
    env = {"CHIFFREX_URL": source.as_uri(), "CHIFFREX_DEST": str(dest), "PATH": ""}
    r = subprocess.run([sys.executable, "-I", str(SCRIPT)], env=env,
                       capture_output=True, text=True, timeout=30)
    return r, dest


def manifeste(dest: Path) -> list[dict]:
    with (dest.parent / "manifeste.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_premier_archivage(tmp_path):
    r, dest = lancer(tmp_path, csv_chiffrex())
    assert r.returncode == 0, r.stderr
    assert (dest / f"{AUJ}.csv").read_bytes() == csv_chiffrex()
    m = manifeste(dest)
    assert len(m) == 1 and m[0]["lignes"] == "1" and m[0]["fichier"] == f"{AUJ}.csv"


def test_relance_identique_ne_duplique_pas(tmp_path):
    lancer(tmp_path, csv_chiffrex())
    r, dest = lancer(tmp_path, csv_chiffrex())
    assert r.returncode == 0
    assert "déjà archivé" in r.stdout
    assert len(list(dest.glob("*.csv"))) == 1
    assert len(manifeste(dest)) == 1


def test_republication_gardee_a_part(tmp_path):
    lancer(tmp_path, csv_chiffrex(prix="1.789"))
    r, dest = lancer(tmp_path, csv_chiffrex(prix="1.801"))
    assert r.returncode == 0
    fichiers = sorted(p.name for p in dest.glob("*.csv"))
    assert len(fichiers) == 2 and fichiers[0] == f"{AUJ}.csv"
    assert fichiers[1].startswith(f"{AUJ}_")
    # L'original n'est pas écrasé
    assert (dest / f"{AUJ}.csv").read_bytes() == csv_chiffrex(prix="1.789")
    assert len(manifeste(dest)) == 2


def test_separateur_virgule_et_bom(tmp_path):
    contenu = b"\xef\xbb\xbf" + csv_chiffrex().decode().replace(";", ",").encode()
    r, dest = lancer(tmp_path, contenu)
    assert r.returncode == 0, r.stderr
    assert (dest / f"{AUJ}.csv").exists()


def test_colonne_manquante_part_en_rejet(tmp_path):
    contenu = b"date_calcul;prix\n2026-12-24;1.7\n"
    r, dest = lancer(tmp_path, contenu)
    assert r.returncode == 1
    assert "colonnes manquantes" in r.stderr
    rejets = list((dest.parent / "rejets").glob("*.csv"))
    assert len(rejets) == 1 and rejets[0].read_bytes() == contenu
    assert not dest.exists() or not list(dest.glob("*.csv"))


def test_date_illisible_part_en_rejet(tmp_path):
    r, dest = lancer(tmp_path, csv_chiffrex(jour="24/12/2026"))
    assert r.returncode == 1
    assert len(list((dest.parent / "rejets").glob("*.csv"))) == 1


def test_fichier_vide_part_en_rejet(tmp_path):
    r, dest = lancer(tmp_path, ENTETE.encode())
    assert r.returncode == 1
    assert "fichier vide" in r.stderr


def test_date_ancienne_avertit(tmp_path):
    r, dest = lancer(tmp_path, csv_chiffrex(jour="2026-01-01"))
    assert r.returncode == 0
    assert "pas aujourd'hui" in r.stderr
    assert (dest / "2026-01-01.csv").exists()
