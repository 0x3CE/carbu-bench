#!/usr/bin/env python3
"""Publie la prévision du jour J dans data/nous/AAAA-MM-JJ.csv, avant 05:00 UTC.

- N'utilise que la pompe jusqu'à J−1 et le gros jusqu'à J−3 (voir modele_ecm).
- Un fichier déjà publié n'est jamais modifié.
- Après 05:00 UTC, rien n'est enregistré : le jour manque, et le script échoue.
- --essai : calcule et affiche, sans rien enregistrer, à n'importe quelle heure.
- --local : lit data/brut au lieu de télécharger.
"""
from __future__ import annotations

import argparse
import io
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE), str(RACINE / "scripts")]

import carbu  # noqa: E402,F401  (avant NumPy)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import archive_marches as am  # noqa: E402
import archive_prix_quotidiens as ap  # noqa: E402
from carbu import experts  # noqa: E402
from carbu.evaluation import evaluer  # noqa: E402
from carbu.marches import SERIES_FRED, cotations_c_l, lire_bce, lire_fred  # noqa: E402
from carbu.modele_ecm import PRODUIT, VERSIONS, prevoir  # noqa: E402
from carbu.prix_quotidiens import lire_brut, serie_quotidienne  # noqa: E402
from carbu.probabilites import COLONNES, distribution  # noqa: E402

HEURE_LIMITE = 5        # UTC
FENETRE_ERREURS = 180   # choisie dans resultats/etape3_probas.md
RECUL = 26 * 7          # couvre 180 origines à J+1 ; élargi de l'horizon ci-dessous
HISTORIQUE_GROS = 1700  # jours : apprentissage + marge habituelle + erreurs passées
TRANCHE_EIA = 1250      # jours par appel : trois séries, moins de 5000 valeurs
TROU_MAX = 3            # jours de pompe manquants tolérés (dernier prix reporté)
SERIES_API = dict(zip(am.SERIES_EIA, SERIES_FRED.values()))


def urls_eia() -> list[str]:
    """Tranches qui se suivent, de quoi couvrir l'historique du mélange."""
    unique = os.environ.get("MARCHES_URL_EIA")
    if not unique and not am.url_eia():
        raise RuntimeError("EIA_API_KEY non définie")
    return [unique] if unique else [am.url_eia(d + TRANCHE_EIA, d) for d in range(0, experts.HISTORIQUE, TRANCHE_EIA)]


def charger(local: bool) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(prix quotidiens €/L, cotations de gros c€/L)."""
    if local:
        brut = RACINE / "data" / "brut"
        prix, fred, bce = brut / "prix_quotidiens.csv", lire_fred(brut / "eia_fred.csv"), brut / "bce_eurusd.csv"
    else:
        urls = urls_eia()
        prix = io.BytesIO(ap.telecharger(ap.URL))
        # set : le jour qui sépare deux tranches est présent dans les deux
        valeurs = sorted({v for u in urls for v in am.lire_eia(am.telecharger(u, am.ENTETES["eia"]))})
        fred = (pd.DataFrame(valeurs, columns=["serie", "date", "valeur"])
                .assign(date=lambda d: pd.to_datetime(d["date"]), valeur=lambda d: d["valeur"].astype(float),
                        serie=lambda d: d["serie"].map(SERIES_API))
                .pivot(index="date", columns="serie", values="valeur").sort_index())
        bce = io.BytesIO(am.telecharger(am.SOURCES["bce"], am.ENTETES["bce"]))
    return serie_quotidienne(lire_brut(prix), "moyenne"), cotations_c_l(fred, lire_bce(bce))


def prevision_du_jour(prix: pd.DataFrame, gros: pd.DataFrame, j: pd.Timestamp) -> pd.DataFrame:
    """Le mélange et les trois versions simples, deux carburants, J+1 à J+7, avec leurs probabilités."""
    veille = j - pd.Timedelta(days=1)
    lignes, completes, au = [], {}, {}
    for carburant, produit in PRODUIT.items():
        p = prix[carburant].dropna()[:veille]        # rien du jour J, même déjà publié
        connus = gros[produit].dropna()[:j - pd.Timedelta(days=3)]
        dernier = p.index.max()
        if (veille - dernier).days > TROU_MAX:
            raise RuntimeError(f"{carburant} : dernier prix connu le {dernier:%Y-%m-%d}, trop ancien")
        p = p.reindex(pd.date_range(p.index.min(), veille)).ffill(limit=TROU_MAX)
        completes[carburant] = p[p.index > veille - pd.Timedelta(days=experts.HISTORIQUE)]
        p = p[p.index > veille - pd.Timedelta(days=HISTORIQUE_GROS)]
        p = p.reindex(pd.date_range(p.index.min(), j))  # J : prix inconnu
        au[carburant] = {"pompe_au": f"{dernier:%Y-%m-%d}", "gros_au": f"{connus.index.max():%Y-%m-%d}"}
        for version, reglage in VERSIONS.items():
            # J ouvre un bloc d'estimation : le modèle est réestimé chaque jour pour J
            debut = j - pd.Timedelta(days=RECUL + 14)
            tout = prevoir(p, connus, carburant, reglage, range(1, 8), debut)
            passe = evaluer(p.to_frame(carburant), tout)
            for h, x in tout[tout.origine == j].groupby("horizon"):
                err = passe[passe.horizon == h].sort_values("origine")["erreur_c"].tail(FENETRE_ERREURS)
                if len(err) < FENETRE_ERREURS:
                    raise RuntimeError(f"{version} {carburant} J+{h} : {len(err)} erreurs passées seulement")
                v = float(x["variation_predite_c"].iloc[0])
                lignes.append({"date_prevision": f"{j:%Y-%m-%d}", "modele": version, "carburant": carburant,
                               "horizon": h, "date_cible": f"{j + pd.Timedelta(days=h):%Y-%m-%d}",
                               "variation_predite_c": v, **distribution(v, err.to_numpy()), **au[carburant]})
    series = pd.DataFrame(completes)
    series = series.reindex(pd.date_range(series.index.min(), j))
    for h in range(1, 8):
        for carburant, r in experts.prevoir_jour(series, gros[:j - pd.Timedelta(days=3)], j, h).items():
            lignes.append({"date_prevision": f"{j:%Y-%m-%d}", "modele": experts.VERSION, "carburant": carburant,
                           "horizon": h, "date_cible": f"{j + pd.Timedelta(days=h):%Y-%m-%d}", **r, **au[carburant]})
    df = pd.DataFrame(lignes)
    valeurs = df[COLONNES + ["variation_predite_c"]].to_numpy(dtype=float)
    if len(df) != (len(VERSIONS) + 1) * len(PRODUIT) * 7 or not np.isfinite(valeurs).all():
        raise RuntimeError("prévision incomplète")
    return df


def afficher(df: pd.DataFrame) -> None:
    for r in df[df.horizon == 7].itertuples():
        print(f"{r.modele:13} {r.carburant:7} J+7 ({r.date_cible}) : {r.variation_predite_c:+.1f} c/L | "
              f"baisse {r.p_baisse:.0%}, stable {r.p_stable:.0%}, hausse {r.p_hausse:.0%} | "
              f"80 % entre {r.q10_c:+.1f} et {r.q90_c:+.1f}")


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--essai", action="store_true")
    a.add_argument("--local", action="store_true")
    a = a.parse_args(argv)
    maintenant = datetime.now(timezone.utc)
    j = pd.Timestamp(maintenant.date())
    cible = Path(os.environ.get("NOUS_DEST", RACINE / "data" / "nous")) / f"{j:%Y-%m-%d}.csv"
    if not a.essai and cible.exists():
        print(f"{cible.name} : déjà publié")
        return 0
    if not a.essai and maintenant.hour >= HEURE_LIMITE:
        print(f"TROP TARD ({maintenant:%H:%M} UTC) : rien n'est enregistré pour {j:%Y-%m-%d}", file=sys.stderr)
        return 1
    df = prevision_du_jour(*charger(a.local), j)
    afficher(df)
    fin = datetime.now(timezone.utc)
    if a.essai:
        print("Essai : rien n'est enregistré.")
        return 0
    if fin.date() != maintenant.date() or fin.hour >= HEURE_LIMITE:
        print("TROP TARD à la fin du calcul : rien n'est enregistré", file=sys.stderr)
        return 1
    df.insert(1, "publie_le_utc", fin.isoformat(timespec="seconds"))
    df["code"] = os.environ.get("GITHUB_SHA", "")[:7]
    cible.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(cible, index=False, float_format="%.4f")
    print(f"publié : {cible}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
