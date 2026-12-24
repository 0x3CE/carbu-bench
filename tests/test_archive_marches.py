"""Tests de plomberie de scripts/archive_marches.py, sans réseau."""
import csv
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "archive_marches.py"
J = date.today()
D1, D2 = (J - timedelta(days=2)).isoformat(), (J - timedelta(days=1)).isoformat()
ANCIEN = (J - timedelta(days=90)).isoformat()


def fred(*lignes):
    return ("observation_date,DCOILBRENTEU,DDFUELNYH,DGASNYH\n" + "".join(lignes)).encode()


def bce(*lignes):
    entete = "KEY,FREQ,TIME_PERIOD,OBS_VALUE,OBS_STATUS\n"
    return (entete + "".join(f"EXR.D.USD.EUR.SP00.A,D,{d},{v},A\n" for d, v in lignes)).encode()


def lancer(tmp: Path, contenu_fred: bytes | None, contenu_bce: bytes | None):
    env = {"MARCHES_DEST": str(tmp / "marches"), "MARCHES_FENETRE_JOURS": "30",
           "MARCHES_ESSAIS": "1", "PATH": ""}
    for nom, contenu in [("fred", contenu_fred), ("bce", contenu_bce)]:
        f = tmp / f"{nom}.csv"
        if contenu is None:
            f.unlink(missing_ok=True)
        else:
            f.write_bytes(contenu)
        env[f"MARCHES_URL_{nom.upper()}"] = f.as_uri()
    r = subprocess.run([sys.executable, "-I", str(SCRIPT)], env=env,
                       capture_output=True, text=True, timeout=30)
    return r, tmp / "marches"


def lire(chemin: Path) -> list[dict]:
    if not chemin.exists():
        return []
    with chemin.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


BASE_FRED = fred(f"{ANCIEN},80,3,2\n", f"{D1},90.1,3.3,2.2\n", f"{D2},.,3.4,\n")
BASE_BCE = bce((D1, "1.07"), (D2, ""))


def test_premier_releve(tmp_path):
    r, dest = lancer(tmp_path, BASE_FRED, BASE_BCE)
    assert r.returncode == 0, r.stderr
    obs = lire(dest / "observations.csv")
    # hors fenêtre et cases vides ignorés : 3 valeurs FRED à D1, 1 à D2, 1 BCE à D1
    assert len(obs) == 5 and {o["date_valeur"] for o in obs} == {D1, D2}
    assert {m["source"]: m["statut"] for m in lire(dest / "manifeste.csv")} == {"fred": "ok", "bce": "ok"}


def test_nouvelle_valeur_et_revision_unique(tmp_path):
    lancer(tmp_path, BASE_FRED, BASE_BCE)
    revu = fred(f"{D1},90.5,3.3,2.2\n", f"{D2},91,3.4,2.3\n")
    lancer(tmp_path, revu, BASE_BCE)
    r, dest = lancer(tmp_path, revu, BASE_BCE)
    assert r.returncode == 0
    obs = lire(dest / "observations.csv")
    assert len(obs) == 7  # + Brent et essence de D2
    rev = lire(dest / "revisions.csv")
    assert len(rev) == 1 and (rev[0]["avant"], rev[0]["apres"]) == ("90.1", "90.5")


def test_une_source_en_echec_n_empeche_pas_l_autre(tmp_path):
    r, dest = lancer(tmp_path, BASE_FRED, None)
    assert r.returncode == 1
    m = {x["source"]: x["statut"] for x in lire(dest / "manifeste.csv")}
    assert m == {"fred": "ok", "bce": "echec_telechargement"}
    assert all(o["source"] == "fred" for o in lire(dest / "observations.csv"))


def test_format_inattendu(tmp_path):
    r, dest = lancer(tmp_path, b"date,prix\n2026-01-01,1\n", BASE_BCE)
    assert r.returncode == 1
    assert len(list((dest / "rejets").glob("fred_*.csv"))) == 1
