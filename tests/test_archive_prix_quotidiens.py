"""Tests de plomberie de scripts/archive_prix_quotidiens.py, sans réseau."""
import csv
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "archive_prix_quotidiens.py"
ENTETE = "date,carburant,prix_moyen,prix_min,prix_max,nb_stations\n"
AUJ = date.today()
J = AUJ.isoformat()
J1 = (AUJ - timedelta(days=1)).isoformat()
ANCIEN = (AUJ - timedelta(days=30)).isoformat()


def ligne(jour, carb="gazole", prix="1.930"):
    return f"{jour},{carb},{prix},1.5,2.5,8000\n"


BASE = ligne(ANCIEN) + ligne(J1) + ligne(J1, prix="1.931") + ligne(J) + ligne(J, "e10", "1.889")


def lancer(tmp: Path, contenu: bytes | None):
    source = tmp / "source.csv"
    if contenu is None:
        source.unlink(missing_ok=True)
    else:
        source.write_bytes(contenu)
    dest = tmp / "data" / "prix_quotidiens"
    env = {"PRIX_URL": source.as_uri(), "PRIX_DEST": str(dest), "PRIX_FENETRE_JOURS": "3",
           "PRIX_ESSAIS": "1", "PATH": ""}
    r = subprocess.run([sys.executable, "-I", str(SCRIPT)], env=env,
                       capture_output=True, text=True, timeout=30)
    return r, dest


def lire(chemin: Path) -> list[dict]:
    if not chemin.exists():
        return []
    with chemin.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_premier_passage_releve_les_jours_recents(tmp_path):
    r, dest = lancer(tmp_path, (ENTETE + BASE).encode())
    assert r.returncode == 0, r.stderr
    inst = lire(dest / "instantanes.csv")
    assert {i["date"] for i in inst} == {J1, J}  # l'ancien jour est hors fenêtre
    assert [(i["date"], i["rang"]) for i in inst if i["carburant"] == "gazole"] == \
        [(J1, "0"), (J1, "1"), (J, "0")]
    assert len({i["vu_le_utc"] for i in inst}) == 1
    m = lire(dest / "manifeste.csv")
    assert m[0]["statut"] == "ok" and m[0]["nouveaux"] == "4" and m[0]["derniere_date"] == J


def test_seuls_les_nouveaux_instantanes_sont_ajoutes(tmp_path):
    lancer(tmp_path, (ENTETE + BASE).encode())
    _, dest = lancer(tmp_path, (ENTETE + BASE).encode())  # rien de neuf
    premier = lire(dest / "instantanes.csv")
    r, dest = lancer(tmp_path, (ENTETE + BASE + ligne(J, prix="1.929")).encode())
    assert r.returncode == 0
    inst = lire(dest / "instantanes.csv")
    assert inst[:len(premier)] == premier  # rien de réécrit
    assert len(inst) == len(premier) + 1 and inst[-1]["rang"] == "1"
    assert [m["nouveaux"] for m in lire(dest / "manifeste.csv")] == ["4", "0", "1"]


def test_revision_journalisee_sans_reecrire(tmp_path):
    lancer(tmp_path, (ENTETE + BASE).encode())
    revu = BASE.replace(ligne(J, "e10", "1.889"), ligne(J, "e10", "1.899"))
    r, dest = lancer(tmp_path, (ENTETE + revu).encode())
    assert r.returncode == 0 and "ATTENTION" in r.stderr
    rev = lire(dest / "revisions.csv")
    assert len(rev) == 1 and (rev[0]["champ"], rev[0]["avant"], rev[0]["apres"]) == \
        ("prix_moyen", "1.889", "1.899")
    e10 = [i for i in lire(dest / "instantanes.csv") if i["carburant"] == "e10"]
    assert [i["prix_moyen"] for i in e10] == ["1.889"]


def test_echec_de_telechargement_laisse_une_trace(tmp_path):
    r, dest = lancer(tmp_path, None)
    assert r.returncode == 1
    m = lire(dest / "manifeste.csv")
    assert len(m) == 1 and m[0]["statut"] == "echec_telechargement"
    assert not (dest / "instantanes.csv").exists()


def test_format_inattendu_part_en_rejet(tmp_path):
    r, dest = lancer(tmp_path, b"date,carburant,prix\n2026-01-01,gazole,1.9\n")
    assert r.returncode == 1
    assert len(list((dest / "rejets").glob("*.csv"))) == 1
    assert lire(dest / "manifeste.csv")[0]["statut"] == "format_inattendu"


def test_dates_non_triees_refusees(tmp_path):
    r, dest = lancer(tmp_path, (ENTETE + ligne(J) + ligne(J1)).encode())
    assert r.returncode == 1 and "non triées" in r.stderr


def test_revision_notee_une_seule_fois(tmp_path):
    lancer(tmp_path, (ENTETE + BASE).encode())
    revu = BASE.replace(ligne(J, "e10", "1.889"), ligne(J, "e10", "1.899"))
    lancer(tmp_path, (ENTETE + revu).encode())
    r, dest = lancer(tmp_path, (ENTETE + revu).encode())  # même contenu révisé
    assert r.returncode == 0 and "ATTENTION" not in r.stderr
    assert len(lire(dest / "revisions.csv")) == 1
