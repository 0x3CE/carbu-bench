"""Tests des données de la page web, sur les fichiers fabriqués du duel."""
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import duel  # noqa: E402
import page  # noqa: E402
from test_duel import fabriquer  # noqa: E402


def test_fiabilite_lue_dans_le_rapport():
    f = page.fiabilite(page.RACINE / "resultats" / "etape4_melange.md")
    assert {x["issue"] for x in f} == {"baisse", "stable", "hausse"}
    n = {i: sum(x["issue"] == i for x in f) for i in ("baisse", "hausse")}
    assert n["baisse"] == n["hausse"] > 0  # la page les met côte à côte


def test_precision_identique_au_rapport():
    p = page.precision(page.RACINE / "resultats" / "etape4_melange.csv")
    assert p["gazole"][-1] == {"h": 7, "modele": 1.85, "naif": 2.01}
    assert p["e10"][-1] == {"h": 7, "modele": 1.41, "naif": 1.56}
    assert [x["h"] for x in p["e10"]] == list(range(1, 8))


def test_page_reprend_la_prevision_jugee(tmp_path):
    fabriquer(tmp_path, 20)
    prev = pd.read_csv(tmp_path / "nous/2027-01-15.csv").assign(q10_c=-2.0, q90_c=2.0)
    jours = pd.date_range("2025-10-01", "2027-01-20")
    prix = pd.DataFrame({c: 1.8 for c in duel.JUGES}, index=jours)
    d = page.construire(prev, prix, tmp_path, True)
    g = d["carburants"]["gazole"]
    assert [p["h"] for p in g["previsions"]] == list(range(1, 8))
    attendu = prev[(prev.modele == duel.JUGEE) & (prev.carburant == "gazole") & (prev.horizon == 7)]
    assert g["previsions"][-1]["variation_c"] == pytest.approx(attendu.variation_predite_c.item(), abs=0.006)
    # rien après la veille de la prévision, et un an au plus
    assert g["historique"][-1][0] == "2027-01-14" and len(g["historique"]) == page.HISTORIQUE
    assert d["suivi"]["gazole"]["jours"] == 20 and d["suivi"]["gazole"]["erreur"] < 1
    assert "NaN" not in json.dumps(d) and "chiffrex" not in json.dumps(d)


def test_sans_prevision_page_inchangee(tmp_path, monkeypatch):
    monkeypatch.setenv("DUEL_DATA", str(tmp_path))
    monkeypatch.setenv("PAGE_SORTIE", str(tmp_path / "donnees.json"))
    assert page.main([]) == 0 and not (tmp_path / "donnees.json").exists()
