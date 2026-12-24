# carbu-bench

Peut-on prévoir le prix moyen national à la pompe (gazole, SP95-E10) mieux que Chiffrex,
et mieux que « demain = aujourd'hui » ? Règles du duel : voir `CLAUDE.md`. Changements de règles : `JOURNAL.md`.

## Arborescence

- `scripts/archive_chiffrex.py` : archive quotidienne des prévisions Chiffrex (bibliothèque standard seule).
- `scripts/archive_prix_quotidiens.py` : horodatage des instantanés intrajournaliers des prix quotidiens (bibliothèque standard seule).
- `carbu/prix_quotidiens.py` : chargement et contrôle des prix quotidiens, moyenne du jour connue à une heure donnée.
- `carbu/evaluation.py` : évaluation commune à tous les modèles (variation, MAE c/L, erreur %).
- `scripts/etape1_naif.py` → `resultats/etape1_naif.md` : erreur du naïf par horizon et par année.
- `data/prix_quotidiens/` : `instantanes.csv` (chaque instantané et l'heure où nous l'avons vu), `revisions.csv`, `manifeste.csv` (chaque tentative, même ratée).
- `data/chiffrex/national/` : une copie par jour, jamais écrasée. `data/chiffrex/manifeste.csv` en garde la trace.
- `data/nous/AAAA-MM-JJ.csv` : nos prévisions, committées avant la vérité.
- `data/evenements.csv` : événements saisis à la main (plafonds, stocks, remises, taxes).
- `data/brut/` : téléchargements volumineux, hors Git.
- `tests/` : tests de plomberie (`python3 -m pytest`).

## Sources et licences

- **Prévisions de prix des carburants : Chiffrex**, diffusées sur data.gouv.fr sous licence
  Creative Commons Attribution (CC BY). Ressource :
  https://www.data.gouv.fr/api/1/datasets/r/f2b868f5-feb8-4fc7-9735-a4f9632b7e98
  Les fichiers de `data/chiffrex/` sont des copies non modifiées.
- **Prix des carburants en France**, ministère de l'Économie, Licence Ouverte / Etalab :
  https://www.prix-carburants.gouv.fr/rubrique/opendata/ et l'agrégat quotidien publié sur data.gouv.fr.
