# evaluation — B1 vs B2 vs EVA-Guard + étude ablative (semaine 15)

```bash
.venv\Scripts\python evaluation\run_experiments.py
```

Rejoue toutes les fenêtres enregistrées dans les agents, pour chaque variante, et écrit
`results/comparaison.csv` et `results/comparaison.md`.

## Unité d'évaluation : l'épisode (un run)

Une attaque est « décidée » si au moins une fenêtre des phases `active` / `post` est marquée attaque.
TP / FP / FN / TN, Precision, Recall, F1, FPR, délai depuis le début de l'attaque : voir `metrics.py`.

## Variantes

| Variante | Question |
|---|---|
| zscore / isolation-forest | quel détecteur pour l'agent 1 (B1) ? |
| k = 2 / 4 | compromis faux positifs / recall du seuil de preuves |
| sans persistance | la persistance (2 fenêtres) réduit-elle les faux positifs ? |
| sans P2P / CHAIN / SYS / RPC | chaque source est-elle indispensable ? |

« sans RAG » n'a de sens qu'avec le vrai LLM (`EVA_LLM=auto` + une clé API) : en mode règles, le RAG ne change pas la décision.

## Résultats actuels (11 épisodes : 7 attaques, 4 anomalies bénignes)

Voir `results/comparaison.md`. En bref :
- z-score : B1 et B2 ont FPR = 1,0 (les 4 bénins font crier « attaque ») ; **EVA-Guard : FPR = 0, Recall = 1,0**.
- Le prix : délai moyen 31 s pour EVA-Guard contre 9 s pour B1.
- Sans P2P : EVA-Guard ne confirme plus rien → source indispensable.
- Sans CHAIN : 2 Eclipses ratées. Sans SYS : 1 DoS raté. Sans RPC : aucun changement (pas de RPC flood dans les données).
- k = 4 : 1 attaque ratée. Sans persistance : même résultat ici, mais plus rapide (21 s).

⚠ 11 épisodes, c'est peu : ces chiffres montrent que la chaîne marche, pas encore une conclusion statistique.
