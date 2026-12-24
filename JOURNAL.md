# Journal

Toute modification d'une règle du duel (voir `CLAUDE.md`) ajoute ici une ligne datée avec sa raison.

| Date | Changement | Raison |
|---|---|---|
| 2026-12-24 | Règles du duel figées (version initiale de `CLAUDE.md`) | Avant tout premier résultat |
| 2026-12-24 | Périmètre : France métropolitaine seulement. Couverture du fichier des prix quotidiens à vérifier contre les archives officielles par station | La cible du duel est la moyenne métropolitaine |
| 2026-12-24 | Prix d'un jour = **moyenne simple** des instantanés publiés pour ce jour (une seule valeur avant le 2026-05-26) | Depuis le 2026-05-26, la source publie jusqu'à 99 instantanés par jour, sans heure, avec 0,8 c d'écart moyen dans la journée |
| 2026-12-24 | Les instantanés sont horodatés par nous au téléchargement (`vu_le_utc`). Une prévision du jour J n'utilise que ceux vus avant 05:00 UTC J. Un téléchargement raté retarde l'horodatage, jamais ne l'avance | La source ne donne pas d'heure de publication |
| 2026-12-24 | Évaluation : horizon h en jours calendaires ; variation P(J+h) − P(J) ; erreur en % rapportée au prix réalisé ; année = celle de la date cible ; un jour sans prix n'est ni origine ni cible | Convention unique pour le naïf et tous les modèles (`carbu/evaluation.py`) |
| 2026-12-24 | Backtest : un modèle qui prévoit depuis l'origine J n'utilise que les prix jusqu'à J−1 | Notre prévision part avant 05:00 UTC, quand la journée J n'est pas encore connue |
| 2026-12-24 | Cotations de gros pour l'étape 2 : Brent, gazole et essence du port de New York (EIA via FRED, domaine public), convertis en c€/L avec l'EUR/USD de la BCE du même jour de valeur. Délai de publication mesuré par `scripts/archive_marches.py` | Pas de cotation Rotterdam quotidienne librement réutilisable ; l'Ufip est reportée à plus tard |
| 2026-12-24 | Prix HT = TTC / (1 + TVA) − accise effective (tarif national + majoration régionale maximale, table `data/fiscalite/accise.csv`, statut de chaque ligne indiqué) | Le modèle relie le prix HT au prix de gros ; l'accise est fixe par litre |
| 2026-12-24 | Relevé quotidien des cotations par l'API de l'EIA au lieu de FRED (mêmes séries). L'historique du backtest reste le fichier FRED téléchargé à la main | FRED ne répond pas aux serveurs de GitHub Actions (deux runs en échec) |
| 2026-12-24 | Étape 2, protocole figé avant tout résultat. Réglages choisis à J+7 sur 2012-05 à 2014-12 parmi 6 (fenêtre de 1, 2 ou 3 ans ; moindres carrés ou moindres écarts absolus), jugement sur 2015-01 à aujourd'hui, sans retour en arrière. Un seul réglage pour les deux carburants | Un réglage choisi sur la période jugée gonflerait le score |
| 2026-12-24 | Étape 2, information disponible à l'origine J : pompe jusqu'à J−1, cotations de gros jusqu'à la date de valeur J−3 (hypothèse, à remplacer par le délai mesuré). Aucun changement de taxe ou de remise à venir n'est anticipé | Le 24/12, la dernière cotation EIA disponible datait du 22/12 ; un jour de marge |
| 2026-12-24 | Étape 2, premier résultat à J+7 sur 2015-2026 : E10 +4,1 % (p = 0,032), gazole +2,5 % (p = 0,34). Condition de sortie remplie pour l'E10, **pas pour le gazole**. Les variantes symétrique et sans prix de gros font mieux, mais elles ont été vues sur la période jugée : les adopter demande une confirmation prospective | Noter le résultat avant toute amélioration, pour ne pas choisir la gagnante après coup |
