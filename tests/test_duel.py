"""Tests du suivi du duel sur des fichiers fabriqués, au vrai format."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import duel  # noqa: E402
from carbu.modele_ecm import VERSIONS  # noqa: E402


def fabriquer(tmp, n, erreur_nous=0.2, erreur_chiffrex=1.0, sans_nous=()):
    """n jours ; chaque concurrent se trompe d'environ sa valeur d'erreur, en c/L."""
    alea = np.random.default_rng(0)
    jours = pd.date_range("2027-01-01", periods=n + 7)
    prix = {c: 180 + alea.normal(0, 1, len(jours)).cumsum().round(1) for c in duel.JUGES}
    (tmp / "chiffrex/national").mkdir(parents=True)
    (tmp / "nous").mkdir()
    for i, j in enumerate(jours):
        lc, ln = [], []
        for c, p in prix.items():
            for h in range(1, 8):
                vrai = p[i + h] - p[i] if i + h < len(p) else 0
                cible = f"{j + pd.Timedelta(days=h):%Y-%m-%d}"
                lc.append([f"{j:%Y-%m-%d}", cible, c, p[i] / 100,
                           (p[i] + vrai + alea.normal(0, erreur_chiffrex)) / 100, 0, "high", h])
                for v in VERSIONS:
                    ln.append([f"{j:%Y-%m-%d}", f"{j:%Y-%m-%d}T03:12:00+00:00", v, c, h, cible,
                               vrai + alea.normal(0, erreur_nous), .3, .4, .3])
        pd.DataFrame(lc, columns=["date_calcul", "date_cible", "type_carburant", "prix_actuel", "prix_predit",
                                  "variation_pourcentage", "confiance", "horizon_jours"]
                     ).to_csv(tmp / f"chiffrex/national/{j:%Y-%m-%d}.csv", index=False)
        if i not in sans_nous:
            pd.DataFrame(ln, columns=["date_prevision", "publie_le_utc", "modele", "carburant", "horizon",
                                      "date_cible", "variation_predite_c", "p_baisse", "p_stable", "p_hausse"]
                         ).to_csv(tmp / f"nous/{j:%Y-%m-%d}.csv", index=False)
    return tmp


def charger(tmp):
    chiffrex, prix = duel.lire_chiffrex(tmp / "chiffrex/national")
    nous = duel.lire_nous(tmp / "nous")
    return duel.comparer(chiffrex, prix, nous), nous, chiffrex


def j7(e):
    return e[(e.carburant == "gazole") & (e.horizon == 7)]


def test_mesure_les_bonnes_erreurs(tmp_path):
    e, _, _ = charger(fabriquer(tmp_path, 60, erreur_nous=0, erreur_chiffrex=1))
    assert e.abs_naif.equals(e.variation_realisee_c.abs())
    assert e["abs_ecm-v1"].max() < 1e-9
    assert e.abs_chiffrex.mean() == pytest.approx(0.8, abs=0.1)  # E|N(0,1)|
    assert j7(e).origine.nunique() == 60


def test_verdicts(tmp_path):
    e, _, _ = charger(fabriquer(tmp_path, 190))
    x = j7(e)
    assert "en cours (83 jours" in duel.verdict(x.head(83))
    assert "VICTOIRE" in duel.verdict(x.head(84)) and "provisoire" in duel.verdict(x.head(84))
    assert "définitif" in duel.verdict(x)


def test_il_faut_battre_les_deux(tmp_path):
    # meilleurs que le naïf, mais moins bons que Chiffrex
    e, _, _ = charger(fabriquer(tmp_path, 90, erreur_nous=1, erreur_chiffrex=0.2))
    assert "pas de victoire" in duel.verdict(j7(e))


def test_jour_manquant_exclu_pour_tous_et_signale(tmp_path):
    e, nous, chiffrex = charger(fabriquer(tmp_path, 20, sans_nous={3}))
    assert pd.Timestamp("2027-01-04") not in set(e.origine)
    assert "nous : 1 (derniers : 2027-01-04)" in duel.rapport(e, nous, chiffrex)


def test_prevision_tardive_ignoree(tmp_path):
    fabriquer(tmp_path, 5)
    f = tmp_path / "nous/2027-01-02.csv"
    f.write_text(f.read_text().replace("T03:12", "T05:00"))
    assert pd.Timestamp("2027-01-02") not in set(duel.lire_nous(tmp_path / "nous").origine)
    # une republication Chiffrex (suffixe) ne remplace pas la première version
    (tmp_path / "chiffrex/national/2027-01-02_abcd1234.csv").write_text("illisible")
    assert duel.lire_chiffrex(tmp_path / "chiffrex/national")[0].origine.nunique() == 12


def test_demarrage_sans_prevision(tmp_path, monkeypatch):
    fabriquer(tmp_path, 1, sans_nous=set(range(8)))
    monkeypatch.setenv("DUEL_DATA", str(tmp_path))
    monkeypatch.setenv("DUEL_SORTIE", str(tmp_path / "duel.md"))
    assert duel.main() == 0 and "Aucune prévision jugeable" in (tmp_path / "duel.md").read_text()
