# carbu-bench

Peut-on prévoir le prix moyen national à la pompe mieux que Chiffrex, et mieux que « demain = aujourd'hui » ?

Le livrable est une réponse chiffrée, positive ou négative. L'interface vient après.

## Qui fait quoi

- **Claude Code fait tout le code** : ingestion, parsing, stockage, CI, tests, graphiques, et aussi modèles, features, walk-forward, métriques et test statistique (décision d'Aj du 2026-12-24 : « les meilleures prévisions possibles »).
- **Aj décide** : sources de données, règles du duel, choix de méthode. Claude Code les lui soumet et explique ses choix.
- Claude Code n'écrit pas dans `.github/workflows` : il écrit le workflow hors du dépôt et dit à Aj où le poser.

## Règles du duel (figées avant le premier résultat)

| Règle | Choix |
|---|---|
| Cible | Prix moyen national TTC, France métropolitaine |
| Carburants jugés | Gazole et SP95-E10. Les autres sont donnés à titre indicatif |
| Horizon principal | J+7. J+1 à J+6 sont secondaires, si Chiffrex les publie |
| Quantité comparée | La **variation** prédite depuis `prix_actuel`, pas le niveau |
| Vérité | `prix_actuel` publié par Chiffrex à la date cible |
| Contrôle | Même calcul avec la moyenne refaite depuis les archives officielles |
| Métrique | MAE en centimes par litre |
| Adversaires | Prévision naïve (variation nulle) et Chiffrex |
| Test | Diebold-Mariano, variance HAC (h-1 retards), correction de Harvey-Leybourne-Newbold |
| Victoire | MAE inférieure aux **deux** adversaires, p < 0,05 contre chacun |
| Verdict | Provisoire à 12 semaines, définitif à 26 semaines |

Pourquoi si long : deux prévisions à J+7 faites deux jours de suite se recouvrent presque entièrement. 12 semaines ne donnent que 12 fenêtres indépendantes par carburant.

Pourquoi juger la variation : les moyennes nationales diffèrent selon la règle de calcul (stations retenues, fraîcheur des prix). Comparer des niveaux mesurerait cet écart, pas la qualité des prévisions.

Une règle ne change qu'avec une ligne datée dans `JOURNAL.md`, qui en donne la raison.

## Équité et fuites de données

- Notre prévision du jour J n'utilise que ce qui était **publié** avant 05:00 UTC le jour J. Chiffrex publie vers 05:15 UTC.
- Chaque source a deux dates : celle de la valeur et celle de sa publication. Les jointures se font sur la seconde.
- Nos prévisions sont committées chaque jour dans `data/nous/AAAA-MM-JJ.csv`, avant de connaître la vérité. L'historique Git sert de preuve.
- Chaque ligne porte la version du modèle. Un nouveau modèle ouvre une nouvelle série et ne réécrit pas l'ancienne.
- Aucun LLM ne note des actualités passées : il peut connaître la suite. En prospectif c'est permis, si la note est figée le jour même.

## Deux évaluations à ne pas mélanger

1. **Backtest historique, 2007 à aujourd'hui** : nous contre le naïf. Chiffrex en est absent, faute d'archive.
2. **Duel prospectif, à partir de la première archive** : nous contre Chiffrex contre le naïf. Seul ce volet permet de dire « meilleur que Chiffrex ».

## Données

| Source | Usage | Accès |
|---|---|---|
| Prévisions Chiffrex (CC BY) | Adversaire | `scripts/archive_chiffrex.py`, chaque jour |
| Prix quotidiens France depuis 2007 (Licence Ouverte), agrégés par Chiffrex | Démarrage rapide | https://www.data.gouv.fr/api/1/datasets/r/024ec307-dd27-44a6-a8ee-d4e10043ffe6 |
| Archives officielles par station, 2007 à 2025, plus l'année en cours (Licence Ouverte, XML zippé) | Contrôle et recalcul | https://www.prix-carburants.gouv.fr/rubrique/opendata/ |
| Cotation Rotterdam gazole et SP95 | Variable principale | **À trancher** : l'Ufip publie des cotations, droits de réutilisation à vérifier |
| Brent, EUR/USD | Variables de repli | À choisir. Vérifier le délai de publication, pas seulement l'historique |
| Événements (plafonds, stocks stratégiques, remises, taxes) | Régimes | `data/evenements.csv`, saisi à la main : date d'annonce, date d'effet, carburant, source |

Citer Chiffrex dans le README (obligation CC BY).

## Étapes

Chaque étape a une condition de sortie. On ne passe pas à la suivante sans elle.

**0. Archiver.** Le workflow tourne et un premier CSV est dans `data/chiffrex/national/`.

**1. Mesurer le naïf.** Calculer la MAE et l'erreur en % du naïf de J+1 à J+7, par année.
Puis refaire le calcul sur la semaine du 8 au 14 septembre 2026. Chiffrex y annonçait 0,58 % à J+3 et 1,68 % à J+7. Le naïf fait-il mieux ou moins bien ?
Résultat indicatif seulement : on ignore la répartition par carburant, et si ces dates sont celles du calcul ou de la cible. Tester les deux.
*Sortie : un tableau du naïf par horizon et par année.*

**2. Modèle à correction d'erreur asymétrique.** Prix HT à la pompe contre cotation de gros, avec des vitesses distinctes à la hausse et à la baisse. Walk-forward à fenêtre glissante.
*Sortie : bat le naïf à J+7 hors échantillon. Sinon, publier le résultat négatif et s'arrêter.*

**3. Duel.** Publier la prévision de l'étape 2 chaque jour, sans attendre un meilleur modèle.
*Sortie : une série quotidienne sans trou.*

**4. Améliorer.** Une idée à la fois, gardée seulement si elle gagne en walk-forward :
- cotation du produit raffiné à la place du Brent ;
- régimes explicites (plafond, stocks stratégiques) ;
- prévision rétrécie vers le naïf ;
- gradient boosting sur les résidus ;
- moyenne de plusieurs modèles.

**5. Montrer.** Une page : les trois courbes d'erreur, le tableau du duel, les euros économisés par plein de 50 L.

## Pièges connus

- 2022 et 2026 sont des régimes à part. Donner leurs résultats séparément, jamais noyés dans une moyenne.
- Un plafond de prix casse la relation entre gros et pompe pour une partie des stations.
- La TVA s'applique aussi à la variation : +1 c HT donne environ +1,2 c TTC. L'accise est fixe par litre.
- Les prix du week-end et des jours fériés n'ont pas de cotation en face.
- Un meilleur score en backtest n'est pas une victoire : seul le duel prospectif compte.
