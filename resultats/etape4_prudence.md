# Étape 4 : corriger la surconfiance de ecm-v1

J+7, hors échantillon. Gain positif : la correction bat ecm-v1. MAE en c/L.

## Fenêtre choisie sur 2013-05 à 2014-12

| Correction | 365 jours | 730 jours |
|---|---|---|
| A amplitude (MAE) | 0.7947 | 0.7692 **choisi** |
| B chances (RPS) | 0.1287 | 0.1266 **choisi** |
| C les deux (RPS) | 0.1322 | 0.1263 **choisi** |

## Jugement

| Correction | Carburant | Période | MAE ecm-v1 → corrigé | Gain | p | Gain RPS | p |
|---|---|---|---|---|---|---|---|
| A amplitude | gazole | 2015-2026 | 1.96 → 1.89 | +3.8 % | 0.051 | -0.5 % | 0.731 |
| A amplitude | gazole | 2015-2021 | 0.95 → 0.95 | -0.1 % | 0.854 | -0.9 % | 0.032 |
| A amplitude | gazole | 2022 | 7.57 → 6.41 | +15.4 % | 0.003 | +16.8 % | 0.043 |
| A amplitude | gazole | 2023-2025 | 1.67 → 1.75 | -4.8 % | 0.154 | -8.3 % | 0.007 |
| A amplitude | gazole | 2026 | 4.41 → 4.44 | -0.7 % | 0.669 | -2.2 % | 0.224 |
| A amplitude | e10 | 2015-2026 | 1.49 → 1.47 | +1.5 % | 0.086 | -1.1 % | 0.166 |
| A amplitude | e10 | 2015-2021 | 0.94 → 0.93 | +0.9 % | 0.271 | -1.6 % | 0.091 |
| A amplitude | e10 | 2022 | 4.90 → 4.76 | +2.8 % | 0.231 | -2.9 % | 0.381 |
| A amplitude | e10 | 2023-2025 | 1.34 → 1.32 | +1.9 % | 0.298 | +0.1 % | 0.947 |
| A amplitude | e10 | 2026 | 2.47 → 2.47 | -0.2 % | 0.940 | +0.1 % | 0.948 |
| B chances | gazole | 2015-2026 | inchangée | |  | +0.5 % | 0.551 |
| B chances | gazole | 2015-2021 | inchangée | |  | -0.2 % | 0.461 |
| B chances | gazole | 2022 | inchangée | |  | +9.9 % | 0.050 |
| B chances | gazole | 2023-2025 | inchangée | |  | -2.7 % | 0.097 |
| B chances | gazole | 2026 | inchangée | |  | -0.1 % | 0.944 |
| B chances | e10 | 2015-2026 | inchangée | |  | +0.0 % | 0.993 |
| B chances | e10 | 2015-2021 | inchangée | |  | -0.1 % | 0.637 |
| B chances | e10 | 2022 | inchangée | |  | -1.3 % | 0.465 |
| B chances | e10 | 2023-2025 | inchangée | |  | +0.7 % | 0.485 |
| B chances | e10 | 2026 | inchangée | |  | +0.2 % | 0.957 |
| C les deux | gazole | 2015-2026 | 1.96 → 1.89 | +3.8 % | 0.051 | -0.7 % | 0.655 |
| C les deux | gazole | 2015-2021 | 0.95 → 0.95 | -0.1 % | 0.854 | -1.2 % | 0.027 |
| C les deux | gazole | 2022 | 7.57 → 6.41 | +15.4 % | 0.003 | +16.7 % | 0.047 |
| C les deux | gazole | 2023-2025 | 1.67 → 1.75 | -4.8 % | 0.154 | -8.3 % | 0.007 |
| C les deux | gazole | 2026 | 4.41 → 4.44 | -0.7 % | 0.669 | -2.5 % | 0.196 |
| C les deux | e10 | 2015-2026 | 1.49 → 1.47 | +1.5 % | 0.086 | -1.4 % | 0.090 |
| C les deux | e10 | 2015-2021 | 0.94 → 0.93 | +0.9 % | 0.271 | -1.7 % | 0.078 |
| C les deux | e10 | 2022 | 4.90 → 4.76 | +2.8 % | 0.231 | -4.0 % | 0.256 |
| C les deux | e10 | 2023-2025 | 1.34 → 1.32 | +1.9 % | 0.298 | -0.2 % | 0.927 |
| C les deux | e10 | 2026 | 2.47 → 2.47 | -0.2 % | 0.940 | -0.7 % | 0.813 |

## Annoncé contre observé, baisse et hausse réunies

| Version | 0-20 % | 20-40 % | 40-60 % | 60-80 % | 80-100 % |
|---|---|---|---|---|---|
| ecm-v1 | 10 → 14 % (n = 7470) | 29 → 29 % (n = 5683) | 49 → 43 % (n = 2750) | 68 → 53 % (n = 1145) | 90 → 61 % (n = 428) |
| A amplitude | 10 → 15 % (n = 6820) | 29 → 30 % (n = 7149) | 48 → 42 % (n = 2679) | 67 → 55 % (n = 644) | 92 → 67 % (n = 184) |
| B chances | 11 → 14 % (n = 6921) | 29 → 29 % (n = 6477) | 49 → 43 % (n = 3023) | 67 → 53 % (n = 835) | 89 → 64 % (n = 220) |
| C les deux | 11 → 15 % (n = 6789) | 29 → 30 % (n = 7190) | 48 → 42 % (n = 2701) | 67 → 54 % (n = 626) | 91 → 66 % (n = 170) |

Facteur d'amplitude moyen (A) : gazole 0.65, e10 0.66. Dernier connu : gazole 0.81, e10 0.80.
