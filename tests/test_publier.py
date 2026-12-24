"""Tests de scripts/publier.py et de carbu/probabilites.py, sans réseau."""
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import publier  # noqa: E402
from carbu.probabilites import ajouter_probabilites, distribution  # noqa: E402

J = pd.Timestamp("2025-06-10")


@pytest.fixture(scope="module")
def donnees():
    jours = pd.date_range(J - pd.Timedelta(days=1750), J + pd.Timedelta(days=10))
    alea = np.random.default_rng(0)
    pas = alea.normal(0, 0.4, (len(jours), 2)).cumsum(axis=0)
    prix = pd.DataFrame({"gazole": 1.70 + pas[:, 0] / 100, "e10": 1.75 + pas[:, 1] / 100}, index=jours)
    gros = pd.DataFrame({"gazole_nyh": 60 + pas[:, 0], "essence_nyh": 55 + pas[:, 1]}, index=jours)
    return prix, gros[gros.index.dayofweek < 5]


@pytest.fixture(scope="module")
def reference(donnees, melange_rapide):
    return publier.prevision_du_jour(*donnees, J)


@pytest.fixture(scope="module", autouse=True)
def melange_rapide():
    """Le vrai calcul du mélange est testé dans test_experts.py ; ici, une réponse immédiate."""
    fixe = {"variation_predite_c": .5, "p_baisse": .2, "p_stable": .4, "p_hausse": .4, "q10_c": -1., "q90_c": 2.}
    with pytest.MonkeyPatch.context() as m:
        m.setattr(publier.experts, "prevoir_jour", lambda series, gros, j, h: {c: fixe for c in publier.PRODUIT})
        yield


def test_urls_eia_couvrent_tout_sans_trou(monkeypatch):
    monkeypatch.delenv("MARCHES_URL_EIA", raising=False)
    monkeypatch.setattr(publier.am, "CLE_EIA", "test")
    bornes = [parse_qs(urlparse(u).query) for u in publier.urls_eia()]
    assert "end" not in bornes[0]
    assert all(b["start"] == s["end"] for b, s in zip(bornes, bornes[1:]))
    debut = pd.Timestamp(bornes[-1]["start"][0])
    assert (pd.Timestamp.now() - debut).days >= publier.experts.HISTORIQUE
    assert 3 * publier.TRANCHE_EIA * 5 / 7 < 5000


def test_complet_et_coherent(reference):
    assert len(reference) == 4 * 2 * 7
    np.testing.assert_allclose(reference[["p_baisse", "p_stable", "p_hausse"]].sum(axis=1), 1)
    assert (reference.q10_c < reference.q90_c).all()
    assert (reference.pompe_au == "2025-06-09").all() and (reference.gros_au == "2025-06-06").all()


def test_le_futur_ne_change_rien(donnees, reference):
    prix, gros = donnees[0].copy(), donnees[1].copy()
    prix[prix.index >= J] += 1
    gros[gros.index > J - pd.Timedelta(days=3)] += 99
    pd.testing.assert_frame_equal(publier.prevision_du_jour(prix, gros, J), reference)


def test_source_en_retard(donnees):
    prix, gros = donnees
    r = publier.prevision_du_jour(prix[:J - pd.Timedelta(days=3)], gros, J)
    assert (r.pompe_au == "2025-06-07").all()  # retard visible dans le fichier
    with pytest.raises(RuntimeError, match="trop ancien"):
        publier.prevision_du_jour(prix[:J - pd.Timedelta(days=6)], gros, J)


def _horloge(monkeypatch, heure):
    class Fixe(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2025, 6, 10, heure, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(publier, "datetime", Fixe)


def test_publication_unique_et_avant_5h(donnees, tmp_path, monkeypatch):
    monkeypatch.setenv("NOUS_DEST", str(tmp_path))
    monkeypatch.setattr(publier, "charger", lambda local: donnees)
    fichier = tmp_path / "2025-06-10.csv"
    _horloge(monkeypatch, 5)
    assert publier.main([]) == 1 and not fichier.exists()  # trop tard
    _horloge(monkeypatch, 3)
    assert publier.main(["--essai"]) == 0 and not fichier.exists()
    assert publier.main([]) == 0
    contenu = fichier.read_bytes()
    assert len(pd.read_csv(fichier)) == 56
    monkeypatch.setattr(publier, "charger", lambda local: pytest.fail("ne doit pas recalculer"))
    assert publier.main([]) == 0 and fichier.read_bytes() == contenu


def test_distribution():
    d = distribution(0.5, np.array([-3.0, 0.0, 0.2, 1.0]))  # issues : -2,5  0,5  0,7  1,5
    assert (d["p_baisse"], d["p_stable"], d["p_hausse"]) == pytest.approx((1.5 / 5.5, 2.5 / 5.5, 1.5 / 5.5))


def test_probabilites_sans_fuite():
    n, h = 60, 7
    e = pd.DataFrame({"origine": pd.date_range("2025-01-01", periods=n), "horizon": h,
                      "variation_predite_c": 0.0, "erreur_c": np.arange(n, dtype=float)})
    r = ajouter_probabilites(e, 10)
    i = 30  # erreurs connues la veille : origines jusqu'à i - h - 1
    assert r.q90_c[i] == pytest.approx(np.quantile(np.arange(i - h - 10, i - h), 0.9))
    assert r.p_baisse[:17].isna().all() and r.p_baisse[17:].notna().all()
