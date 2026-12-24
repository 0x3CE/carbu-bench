# Étape 3 : les probabilités sont-elles justes ?

J+7, hors échantillon. Baisse ≤ −1 c/L, hausse ≥ +1 c/L, stable entre les deux.

## Fenêtre d'erreurs passées, choisie sur 2013-05 à 2014-12

| Jours | RPS moyen (plus bas = mieux) |
|---|---|
| 90 | 0.1306 |
| 180 | 0.1272 **choisi** |
| 365 | 0.1277 |

## Gain des probabilités sur un naïf qui annonce les fréquences récentes

| Version | Carburant | Période | Gain RPS | p | Intervalle 80 % : couverture réelle |
|---|---|---|---|---|---|
| ecm-v1 | gazole | 2015-2026 | +10.6 % | < 0.001 | 76 % |
| ecm-v1 | gazole | 2015-2021 | +16.3 % | < 0.001 | 76 % |
| ecm-v1 | gazole | 2022 | -20.4 % | 0.069 | 67 % |
| ecm-v1 | gazole | 2023-2025 | +10.5 % | < 0.001 | 80 % |
| ecm-v1 | gazole | 2026 | +14.7 % | 0.026 | 74 % |
| ecm-v1 | e10 | 2015-2026 | +11.6 % | < 0.001 | 75 % |
| ecm-v1 | e10 | 2015-2021 | +15.8 % | < 0.001 | 75 % |
| ecm-v1 | e10 | 2022 | +5.4 % | 0.415 | 66 % |
| ecm-v1 | e10 | 2023-2025 | +5.6 % | 0.119 | 79 % |
| ecm-v1 | e10 | 2026 | +12.1 % | 0.117 | 73 % |
| ecm-sym-v1 | gazole | 2015-2026 | +12.0 % | < 0.001 | 76 % |
| ecm-sym-v1 | e10 | 2015-2026 | +13.7 % | < 0.001 | 75 % |
| sans-gros-v1 | gazole | 2015-2026 | +10.2 % | < 0.001 | 76 % |
| sans-gros-v1 | e10 | 2015-2026 | +11.6 % | < 0.001 | 76 % |

## Annoncé contre observé (ecm-v1, deux carburants, 2015-2026)

| Issue | Probabilité annoncée | Moyenne annoncée | Fréquence observée | n |
|---|---|---|---|---|
| baisse | 0-20 % | 9 % | 13 % | 4204 |
| baisse | 20-40 % | 29 % | 29 % | 2484 |
| baisse | 40-60 % | 49 % | 43 % | 1211 |
| baisse | 60-80 % | 68 % | 58 % | 633 |
| baisse | 80-100 % | 90 % | 68 % | 206 |
| hausse | 0-20 % | 11 % | 17 % | 3266 |
| hausse | 20-40 % | 29 % | 29 % | 3199 |
| hausse | 40-60 % | 49 % | 43 % | 1539 |
| hausse | 60-80 % | 68 % | 48 % | 512 |
| hausse | 80-100 % | 90 % | 54 % | 222 |
| stable | 0-20 % | 11 % | 20 % | 1408 |
| stable | 20-40 % | 31 % | 37 % | 1943 |
| stable | 40-60 % | 50 % | 52 % | 3302 |
| stable | 60-80 % | 67 % | 60 % | 2062 |
| stable | 80-100 % | 82 % | 78 % | 23 |
