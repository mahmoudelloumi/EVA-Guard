# detection — Détection ML (Baseline 1, semaines 9–10)

```bash
.venv\Scripts\python detection\train.py
```

## Les modèles

| Modèle | Type | Appris sur | Rôle |
|---|---|---|---|
| **Isolation Forest** | non supervisé | seulement les fenêtres normales | score d'anomalie ; seuil = 99e percentile du normal. Peut être utilisé par l'agent Détection (`--detector iforest`) |
| **XGBoost** | supervisé | toutes les fenêtres, avec les labels | classe : normal / eclipse / dos_p2p |
| **Random Forest** | supervisé | idem | comparaison |

Les features sont les 18 mesures surveillées par l'agent Détection (`agents/detection.py`, liste `WATCHED`).

## Validation : split PAR RUN

`GroupKFold` à 5 plis : un run entier est soit dans le train, soit dans le test.
Les fenêtres hors expérience sont groupées par blocs de 5 min.
Sinon, des fenêtres voisines du même run seraient dans le train ET dans le test : c'est une **fuite de données**,
et les résultats seraient trop beaux et faux.

## Premiers résultats (385 fenêtres, 23 groupes — à refaire avec plus de données)

| Modèle | Résultat (validation croisée par run) |
|---|---|
| Isolation Forest | précision 0,91 · recall 0,59 (par fenêtre) · alerte sur 1,4 % des fenêtres bénignes |
| Random Forest | F1 macro 0,86 (dos_p2p 0,91 · eclipse 0,68 · normal 0,98) |
| XGBoost | F1 macro 0,66 (peu de données pour lui) |

Le recall par fenêtre est bas pour une raison simple : les premières fenêtres d'une attaque sont étiquetées
« attaque » alors que l'effet n'est pas encore visible (ex. l'Eclipse met ~40 s à couper les pairs honnêtes).

## z-score ou Isolation Forest pour B1 ?

- **z-score** (défaut, « moyenne + 3σ » comme dans le plan) : très sensible. Il détecte vite (~9 s),
  mais il sonne aussi sur les anomalies bénignes : c'est le cas que EVA-Guard doit corriger.
- **Isolation Forest** : plus prudent. Sur nos 4 anomalies bénignes, il ne sonne pas,
  mais il détecte plus tard (~23 s).

Les deux sont comparés dans `evaluation/results/comparaison.md`.
