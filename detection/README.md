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

## Résultats (2 990 fenêtres, 165 groupes, après la campagne)

| Modèle | Résultat (validation croisée par run) |
|---|---|
| Isolation Forest | précision 0,68 · recall 0,22 (par fenêtre) · alerte sur 1,5 % des fenêtres normales |
| Random Forest | F1 macro 0,97 (dos_p2p 0,97 · eclipse 0,95 · normal 1,00) |
| XGBoost | F1 macro 0,97 (dos_p2p 0,97 · eclipse 0,95 · normal 1,00) |

Avec plus de données, XGBoost et Random Forest deviennent très bons. Mais attention : ils sont
**supervisés**, ils ne reconnaissent que les attaques qu'ils ont déjà vues. L'Isolation Forest, lui, n'a
jamais vu d'attaque : son recall par fenêtre est bas, parce que les attaques faibles (DoS « faible »)
et le début des attaques ressemblent beaucoup au normal (ex. l'Eclipse met ~40 s à couper les pairs honnêtes).

## z-score ou Isolation Forest pour B1 ?

- **z-score** (défaut, « moyenne + 3σ » comme dans le plan) : très sensible. Il détecte vite (~9 s),
  mais il sonne aussi sur les anomalies bénignes : c'est le cas que EVA-Guard doit corriger.
- **Isolation Forest** : plus prudent. Il sonne sur 7 des 42 non-attaques (au lieu de 37),
  mais il rate 11 attaques sur 37 et détecte plus tard (~37 s).

Les deux sont comparés dans `evaluation/results/comparaison.md`.
