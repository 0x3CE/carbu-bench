"""Tests de plomberie de scripts/archive_marches.py, sans réseau."""
import csv
import json
import subprocess
import sys
import threading
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "archive_marches.py"
J = date.today()
D1, D2 = (J - timedelta(days=2)).isoformat(), (J - timedelta(days=1)).isoformat()
ANCIEN = (J - timedelta(days=90)).isoformat()
BRENT, GAZOLE, ESSENCE = "RBRTE", "EER_EPD2DXL0_PF4_Y35NY_DPG", "EER_EPMRU_PF4_Y35NY_DPG"
CLE = "cle-factice-de-test"


def eia(*lignes):
    data = [{"period": d, "series": s, "value": v, "units": "$"} for d, s, v in lignes]
    return json.dumps({"response": {"total": str(len(data)), "data": data}}).encode()


def bce(*lignes):
    entete = "KEY,FREQ,TIME_PERIOD,OBS_VALUE,OBS_STATUS\n"
    return (entete + "".join(f"EXR.D.USD.EUR.SP00.A,D,{d},{v},A\n" for d, v in lignes)).encode()


def lancer(tmp: Path, contenu_eia: bytes | None, contenu_bce: bytes | None, **extra):
    env = {"MARCHES_DEST": str(tmp / "marches"), "MARCHES_FENETRE_JOURS": "30",
           "MARCHES_ESSAIS": "1", "EIA_API_KEY": CLE, "PATH": ""}
    for nom, contenu in [("eia", contenu_eia), ("bce", contenu_bce)]:
        f = tmp / f"{nom}.brut"
        if contenu is None:
            f.unlink(missing_ok=True)
        else:
            f.write_bytes(contenu)
        env[f"MARCHES_URL_{nom.upper()}"] = f.as_uri()
    env.update(extra)
    r = subprocess.run([sys.executable, "-I", str(SCRIPT)], env=env,
                       capture_output=True, text=True, timeout=30)
    return r, tmp / "marches"


def lire(chemin: Path) -> list[dict]:
    if not chemin.exists():
        return []
    with chemin.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


BASE_EIA = eia((ANCIEN, BRENT, "80"), (D1, BRENT, "90.1"), (D1, GAZOLE, "3.3"), (D1, ESSENCE, "2.2"),
               (D2, GAZOLE, "3.4"), (D2, BRENT, None))
BASE_BCE = bce((D1, "1.07"), (D2, ""))


def test_premier_releve(tmp_path):
    r, dest = lancer(tmp_path, BASE_EIA, BASE_BCE)
    assert r.returncode == 0, r.stderr
    obs = lire(dest / "observations.csv")
    # hors fenêtre et valeurs vides ignorées : 3 valeurs EIA à D1, 1 à D2, 1 BCE à D1
    assert len(obs) == 5 and {o["date_valeur"] for o in obs} == {D1, D2}
    assert {m["source"]: m["statut"] for m in lire(dest / "manifeste.csv")} == {"eia": "ok", "bce": "ok"}


def test_nouvelle_valeur_et_revision_unique(tmp_path):
    lancer(tmp_path, BASE_EIA, BASE_BCE)
    revu = eia((D1, BRENT, "90.5"), (D1, GAZOLE, "3.3"), (D1, ESSENCE, "2.2"),
               (D2, BRENT, "91"), (D2, GAZOLE, "3.4"), (D2, ESSENCE, "2.3"))
    lancer(tmp_path, revu, BASE_BCE)
    r, dest = lancer(tmp_path, revu, BASE_BCE)
    assert r.returncode == 0
    assert len(lire(dest / "observations.csv")) == 7  # + Brent et essence de D2
    rev = lire(dest / "revisions.csv")
    assert len(rev) == 1 and (rev[0]["avant"], rev[0]["apres"]) == ("90.1", "90.5")


def test_une_source_en_echec_n_empeche_pas_l_autre(tmp_path):
    r, dest = lancer(tmp_path, BASE_EIA, None)
    assert r.returncode == 1
    m = {x["source"]: x["statut"] for x in lire(dest / "manifeste.csv")}
    assert m == {"eia": "ok", "bce": "echec_telechargement"}
    assert all(o["source"] == "eia" for o in lire(dest / "observations.csv"))


def test_cle_absente(tmp_path):
    r, dest = lancer(tmp_path, None, BASE_BCE, EIA_API_KEY="", MARCHES_URL_EIA="")
    assert r.returncode == 1
    m = {x["source"]: x["statut"] for x in lire(dest / "manifeste.csv")}
    assert m == {"eia": "cle_absente", "bce": "ok"}


def test_serie_manquante_refusee(tmp_path):
    r, _ = lancer(tmp_path, eia((D1, BRENT, "90")), BASE_BCE)
    assert r.returncode == 1 and "séries EIA absentes" in r.stderr


def test_la_cle_n_est_jamais_ecrite(tmp_path):
    fuite = json.dumps({"error": "refus", "request": {"api_key": CLE}}).encode()
    r, dest = lancer(tmp_path, fuite, BASE_BCE)
    assert r.returncode == 1
    assert len(list((dest / "rejets").glob("eia_*"))) == 1
    assert CLE not in r.stdout + r.stderr
    for f in dest.rglob("*"):
        assert not f.is_file() or CLE not in f.read_text(encoding="utf-8")


def test_motif_du_refus_note_sans_la_cle(tmp_path):
    class Refus(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(403)
            self.end_headers()
            self.wfile.write(json.dumps({"error": {"code": "API_KEY_INVALID", "cle": CLE}}).encode())

        def log_message(self, *args):
            pass

    serveur = HTTPServer(("127.0.0.1", 0), Refus)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    try:
        r, dest = lancer(tmp_path, None, BASE_BCE,
                         MARCHES_URL_EIA=f"http://127.0.0.1:{serveur.server_port}/")
    finally:
        serveur.shutdown()
    assert r.returncode == 1
    m = {x["source"]: x for x in lire(dest / "manifeste.csv")}
    assert "403" in m["eia"]["detail"] and "API_KEY_INVALID" in m["eia"]["detail"]
    assert CLE not in m["eia"]["detail"] + r.stdout + r.stderr


def test_nom_de_client_accepte_par_l_eia(tmp_path):
    class PareFeu(BaseHTTPRequestHandler):
        def do_GET(self):
            refus = "carbu-bench" in self.headers.get("User-Agent", "")
            self.send_response(403 if refus else 200)
            self.end_headers()
            self.wfile.write(b"Access Denied" if refus else BASE_EIA)

        def log_message(self, *args):
            pass

    serveur = HTTPServer(("127.0.0.1", 0), PareFeu)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    try:
        r, _ = lancer(tmp_path, None, BASE_BCE,
                      MARCHES_URL_EIA=f"http://127.0.0.1:{serveur.server_port}/")
    finally:
        serveur.shutdown()
    assert r.returncode == 0, r.stderr
