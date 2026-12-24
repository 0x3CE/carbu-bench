"""Tests de plomberie du chargement des prix quotidiens (fichiers synthétiques)."""
import math

import pytest

from carbu.prix_quotidiens import FormatInattendu, lire_brut, serie_quotidienne

ENTETE = "date,carburant,prix_moyen,prix_min,prix_max,nb_stations\n"


def ecrire(tmp_path, lignes: str):
    p = tmp_path / "prix.csv"
    p.write_text(ENTETE + lignes, encoding="utf-8")
    return p


AVEC_INSTANTANES = (
    "2026-05-25,gazole,2.000,1.5,2.5,8000\n"
    "2026-05-25,e10,1.900,1.5,2.5,7000\n"
    "2026-05-26,gazole,2.010,1.5,2.5,8000\n"
    "2026-05-26,e10,1.910,1.5,2.5,7000\n"
    "2026-05-26,gazole,2.020,1.5,2.5,8010\n"
    "2026-05-26,e10,1.920,1.5,2.5,7010\n"
    "2026-05-26,gazole,2.060,1.5,2.5,8020\n"
)


def test_rang_et_nombre_d_instantanes(tmp_path):
    df = lire_brut(ecrire(tmp_path, AVEC_INSTANTANES))
    g = df[(df.carburant == "gazole") & (df.date == "2026-05-26")]
    assert list(g.rang) == [0, 1, 2]
    assert set(g.n_instantanes) == {3}
    assert df[df.date == "2026-05-25"].n_instantanes.eq(1).all()


@pytest.mark.parametrize("regle,attendu", [("premier", 2.010), ("dernier", 2.060), ("moyenne", 2.030)])
def test_regles_d_agregation(tmp_path, regle, attendu):
    s = serie_quotidienne(lire_brut(ecrire(tmp_path, AVEC_INSTANTANES)), regle)
    assert s.loc["2026-05-26", "gazole"] == pytest.approx(attendu)
    # Un seul instantané : les trois règles donnent la même valeur
    assert s.loc["2026-05-25", "gazole"] == pytest.approx(2.000)
    assert list(s.columns) == ["e10", "gazole"]
    assert s.index.is_monotonic_increasing


def test_regle_obligatoire(tmp_path):
    brut = lire_brut(ecrire(tmp_path, AVEC_INSTANTANES))
    with pytest.raises(TypeError):
        serie_quotidienne(brut)  # pas de règle par défaut, volontairement
    with pytest.raises(ValueError):
        serie_quotidienne(brut, "median")


def test_carburant_absent_reste_nan(tmp_path):
    p = ecrire(tmp_path, "2026-01-01,gazole,2.0,1.5,2.5,8000\n2026-01-02,gazole,2.0,1.5,2.5,8000\n"
                         "2026-01-02,e10,1.9,1.5,2.5,7000\n")
    s = serie_quotidienne(lire_brut(p), "dernier")
    assert math.isnan(s.loc["2026-01-01", "e10"])


@pytest.mark.parametrize("contenu,message", [
    ("2026-01-01,gazole,2.0,1.5,2.5,8000\n2025-12-31,gazole,2.0,1.5,2.5,8000\n", "non triées"),
    ("2026-01-01,diesel,2.0,1.5,2.5,8000\n", "inconnus"),
    ("01/01/2026,gazole,2.0,1.5,2.5,8000\n", "date illisible"),
    ("2026-01-01,gazole,2.0,2.1,2.5,8000\n", "incohérentes"),
    ("2026-01-01,gazole,,1.5,2.5,8000\n", "manquantes"),
    ("", "vide"),
])
def test_format_inattendu(tmp_path, contenu, message):
    with pytest.raises(FormatInattendu, match=message):
        lire_brut(ecrire(tmp_path, contenu))


def test_colonnes_changees(tmp_path):
    p = tmp_path / "prix.csv"
    p.write_text("date,carburant,prix\n2026-01-01,gazole,2.0\n", encoding="utf-8")
    with pytest.raises(FormatInattendu, match="colonnes"):
        lire_brut(p)


INSTANTANES = (
    "date,carburant,rang,prix_moyen,prix_min,prix_max,nb_stations,vu_le_utc\n"
    "2026-12-23,gazole,0,1.920,1.5,2.5,8000,2026-12-23T08:00:00+00:00\n"
    "2026-12-23,gazole,1,1.930,1.5,2.5,8000,2026-12-23T20:00:00+00:00\n"
    "2026-12-24,gazole,0,1.940,1.5,2.5,8000,2026-12-24T04:00:00+00:00\n"
    "2026-12-24,gazole,1,1.960,1.5,2.5,8000,2026-12-24T06:00:00+00:00\n"
)


def test_moyenne_connue_ne_voit_pas_le_futur(tmp_path):
    from carbu.prix_quotidiens import lire_instantanes, moyenne_connue
    p = tmp_path / "instantanes.csv"
    p.write_text(INSTANTANES, encoding="utf-8")
    inst = lire_instantanes(p)
    m = moyenne_connue(inst, "2026-12-24T05:00:00Z").set_index("date")
    assert m.loc["2026-12-23", "prix_moyen"] == pytest.approx(1.925)
    assert m.loc["2026-12-24", "n_instantanes"] == 1  # l'instantané de 06:00 est exclu
    assert m.loc["2026-12-24", "prix_moyen"] == pytest.approx(1.940)
    assert moyenne_connue(inst, "2026-12-23T08:00:00Z").empty  # borne exclue
    with pytest.raises(ValueError, match="fuseau"):
        moyenne_connue(inst, "2026-12-24T05:00:00")
