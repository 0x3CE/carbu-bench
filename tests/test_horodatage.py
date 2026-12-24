"""L'heure notée est celle de la réception, pas celle du début du téléchargement."""
import csv
import json
import subprocess
import sys
import threading
import time
from datetime import date, datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
J = date.today().isoformat()
PRIX = f"date,carburant,prix_moyen,prix_min,prix_max,nb_stations\n{J},gazole,1.9,1.5,2.5,8000\n"
EIA = json.dumps({"response": {"data": [
    {"period": J, "series": s, "value": "2"}
    for s in ("RBRTE", "EER_EPD2DXL0_PF4_Y35NY_DPG", "EER_EPMRU_PF4_Y35NY_DPG")]}})
BCE = f"KEY,TIME_PERIOD,OBS_VALUE\nEXR.D.USD.EUR.SP00.A,{J},1.07\n"


@pytest.mark.parametrize("script,contenus,sortie", [
    ("archive_prix_quotidiens.py", {"PRIX_URL": PRIX}, "instantanes.csv"),
    ("archive_marches.py", {"MARCHES_URL_EIA": EIA, "MARCHES_URL_BCE": BCE}, "observations.csv"),
])
def test_heure_de_reception(tmp_path, script, contenus, sortie):
    recu = []

    class Lent(BaseHTTPRequestHandler):
        def do_GET(self):
            time.sleep(1.5)
            recu.append(datetime.now(timezone.utc).replace(microsecond=0))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(contenus[self.path[1:]].encode())

        def log_message(self, *args):
            pass

    serveur = HTTPServer(("127.0.0.1", 0), Lent)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    env = {c: f"http://127.0.0.1:{serveur.server_port}/{c}" for c in contenus}
    env |= {"PRIX_DEST": str(tmp_path), "MARCHES_DEST": str(tmp_path), "PATH": ""}
    try:
        r = subprocess.run([sys.executable, "-I", str(SCRIPTS / script)], env=env,
                           capture_output=True, text=True, timeout=30)
    finally:
        serveur.shutdown()
    assert r.returncode == 0, r.stderr
    with (tmp_path / sortie).open(encoding="utf-8") as f:
        vus = sorted({datetime.fromisoformat(l["vu_le_utc"]) for l in csv.DictReader(f)})
    assert len(vus) == len(contenus)  # une heure par source, dans l'ordre de réception
    assert all(v >= heure for v, heure in zip(vus, recu))
