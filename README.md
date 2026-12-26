# carbu-bench

Peut-on prévoir le prix moyen national à la pompe (gazole, SP95-E10) mieux que Chiffrex,
et mieux que « demain = aujourd'hui » ? Règles du duel : voir `CLAUDE.md`. Changements de règles : `JOURNAL.md`.

## Arborescence

- `scripts/archive_chiffrex.py` : archive quotidienne des prévisions Chiffrex (bibliothèque standard seule).
- `scripts/archive_prix_quotidiens.py` : horodatage des instantanés intrajournaliers des prix quotidiens (bibliothèque standard seule).
- `carbu/prix_quotidiens.py` : chargement et contrôle des prix quotidiens, moyenne du jour connue à une heure donnée.
- `carbu/evaluation.py` : évaluation commune à tous les modèles (variation, MAE c/L, erreur %).
- `scripts/etape1_naif.py` → `resultats/etape1_naif.md` : erreur du naïf par horizon et par année.
- `carbu/fiscalite.py` + `data/fiscalite/` : accise (TICPE) et TVA depuis 2007, passage TTC → HT. Chaque taux porte sa source et son statut.
- `carbu/marches.py` : Brent et produits raffinés (EIA via FRED), EUR/USD (BCE), en c€/L.
- `scripts/archive_marches.py` → `data/marches/` : horodatage des cotations, pour mesurer leur délai de publication.
- `carbu/modele_ecm.py` : modèle à correction d'erreur asymétrique. `scripts/etape2_ecm.py` → `resultats/etape2_ecm.md` : comparaison au naïf hors échantillon.
- `carbu/probabilites.py` : probabilités de baisse, de stabilité et de hausse. Leur fiabilité : `scripts/etape3_probas.py` → `resultats/etape3_probas.md`.
- `carbu/prudence.py` : corrections de la surconfiance, testées et non retenues. `scripts/etape4_prudence.py` → `resultats/etape4_prudence.md`.
- `carbu/experts.py`, `carbu/boosting.py`, `carbu/melange.py` : `melange-v1`, la version affichée et jugée. Moyenne de sept modèles, dont des arbres boostés. `scripts/etape4_melange.py` → `resultats/etape4_melange.md`.
- `scripts/publier.py` → `data/nous/` : prévision du jour, avant 05:00 UTC (`--essai --local` pour l'afficher sans l'enregistrer).
- `scripts/duel.py` → `resultats/duel.md` : tableau du duel, mis à jour chaque nuit.
- `scripts/controle.py` : vérifie chaque jour que les données sont là, complètes et plausibles. Avec `--issue`, ouvre une issue GitHub en cas de panne et la ferme au retour à la normale.
- `docs/` : le site (GitHub Pages), sans dépendance ni build. Quatre pages (`index`, `stations`, `previsions`, `comprendre`), `y.html` (choix de l'appli après le QR code), `css/`, `js/` (modules). `scripts/page.py` prépare `docs/donnees.json` chaque nuit.
- `tests/web/` : tests du site (`node --test tests/web/*.test.mjs`, Node 22 ou plus). Voir le site en local : `python3 -m http.server -d docs 8000`, puis http://localhost:8000.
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
- **Cotations : U.S. Energy Information Administration (EIA)**. `data/marches/` contient les valeurs d'origine ; les prix en c€/L sont calculés par nous (conversion avec le taux BCE) et ne sont pas des données de l'EIA. L'EIA n'approuve ni ne cautionne ce projet. Historique via FRED (Federal Reserve Bank of St. Louis), relevé quotidien via l'API de l'EIA (clé dans le secret GitHub `EIA_API_KEY`).
- **Taux de change de référence EUR/USD**, Banque centrale européenne.
- **Barèmes de l'accise** : Institut des politiques publiques (barèmes IPP), complétés par Wikipédia, voir `data/fiscalite/accise.csv`.
- **Prix des carburants en France**, ministère de l'Économie, Licence Ouverte / Etalab :
  https://www.prix-carburants.gouv.fr/rubrique/opendata/ et l'agrégat quotidien publié sur data.gouv.fr.
