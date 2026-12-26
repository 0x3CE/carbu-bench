"""Tests de scripts/controle.py sur des fichiers fabriqués, sans réseau ni GitHub."""
import csv
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import controle  # noqa: E402

J = date(2027, 1, 13)  # un mercredi
MIDI = datetime(2027, 1, 13, 12, tzinfo=timezone.utc)


def ecrire(chemin, lignes):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0]))
        w.writeheader()
        w.writerows(lignes)


def prevision(heure="03:12:00"):
    return [{"publie_le_utc": f"{J}T{heure}+00:00", "modele": m, "carburant": c, "horizon": h,
             "variation_predite_c": 0.5, "p_baisse": .2, "p_stable": .5, "p_hausse": .3}
            for m in controle.MODELES for c in controle.JUGES for h in range(1, 8)]


def pompe(prix=(1.90, 1.91, 1.92), fin=J - timedelta(days=1)):
    return [{"date": fin - timedelta(days=len(prix) - 1 - i), "carburant": c, "prix_moyen": p}
            for c in controle.JUGES for i, p in enumerate(prix)]


def marches(jour=J - timedelta(days=2)):
    return [{"serie": s, "date_valeur": jour} for s in controle.SERIES]


@pytest.fixture
def d(tmp_path, monkeypatch):
    """Des données saines ; chaque test en casse une."""
    monkeypatch.setattr(controle, "DONNEES", tmp_path)
    ecrire(tmp_path / f"nous/{J}.csv", prevision())
    ecrire(tmp_path / f"chiffrex/national/{J - timedelta(days=1)}.csv",
           [{"type_carburant": c, "horizon_jours": h, "prix_actuel": 1.9, "prix_predit": 1.91}
            for c in controle.JUGES for h in range(1, 8)])
    ecrire(tmp_path / "prix_quotidiens/instantanes.csv", pompe())
    ecrire(tmp_path / "marches/observations.csv", marches())
    return tmp_path


def seul(texte):
    problemes = controle.controler(MIDI)
    assert problemes and all(texte in p for p in problemes), problemes


def test_tout_va_bien(d):
    assert controle.controler(MIDI) == []


def test_modeles_et_heure_identiques_a_publier():
    import duel
    import publier
    assert set(controle.MODELES) == set(duel.MODELES) and controle.HEURE_LIMITE == publier.HEURE_LIMITE


def test_prevision_absente(d):
    (d / f"nous/{J}.csv").unlink()
    seul("aucune prévision")


def test_avant_5h_on_controle_la_veille(d):
    (d / f"nous/{J}.csv").unlink()
    nuit = controle.controler(datetime(2027, 1, 13, 4, 59, tzinfo=timezone.utc))
    assert any(f"pour le {J - timedelta(days=1)}" in p for p in nuit) and not any(f"pour le {J}" in p for p in nuit)


@pytest.mark.parametrize("lignes, texte", [
    (prevision()[:-1], "incomplète"),
    (prevision()[:-1] + prevision()[:1], "incomplète"),   # bon nombre de lignes, mais un doublon
    (prevision("05:00:00"), "après 05:00"),
    ([{**l, "p_hausse": .9} for l in prevision()], "100 %"),
    ([{**l, "variation_predite_c": "nan"} for l in prevision()], "illisible"),
])
def test_prevision_defectueuse(d, lignes, texte):
    ecrire(d / f"nous/{J}.csv", lignes)
    seul(texte)


def test_chiffrex_absent(d):
    (d / f"chiffrex/national/{J - timedelta(days=1)}.csv").unlink()
    seul("Chiffrex")


@pytest.mark.parametrize("lignes, texte", [
    (pompe(fin=J - timedelta(days=3)), "dernière valeur"),
    (pompe((1.90, 1.91, 191.0)), "du 2027-01-12"),
    (pompe((1.90, 1.90, 1.99)), "saut de +9.0"),
])
def test_pompe(d, lignes, texte):
    ecrire(d / "prix_quotidiens/instantanes.csv", lignes)
    seul(texte)


def test_marches_en_retard_en_jours_ouvres(d):
    ecrire(d / "marches/observations.csv", marches(date(2027, 1, 6)))   # 5 jours ouvrés
    assert controle.controler(MIDI) == []
    ecrire(d / "marches/observations.csv", marches(date(2027, 1, 5)))
    seul("cotation")


def test_fichier_manquant_ne_bloque_pas_les_autres(d):
    (d / "marches/observations.csv").unlink()
    (d / f"nous/{J}.csv").unlink()
    assert len(controle.controler(MIDI)) == 2


def test_cycle_de_vie_de_l_issue(monkeypatch):
    issues, actions = [], []

    def faux_gh(_, verbe, *args):
        actions.append(verbe)
        if verbe == "list":
            return json.dumps([{"number": 7, "title": controle.TITRE}] if issues else [])
        if verbe == "view":
            return json.dumps(issues)
        if verbe == "close":
            issues.clear()
        else:
            issues.append(args[args.index("--body") + 1])
        return ""
    monkeypatch.setattr(controle, "gh", faux_gh)
    for problemes in ([], ["a"], ["a"], ["b"], ["b"], [], []):
        controle.tenir_issue(problemes)
    assert [a for a in actions if a not in ("list", "view")] == ["create", "comment", "close"]
