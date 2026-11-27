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

« sans RAG » n'a de sens qu'avec un vrai LLM : en mode règles, le RAG ne change pas la décision.
Avec un LLM, la variante est ajoutée toute seule, et les résultats vont dans `results/comparaison_llm.*` :

```powershell
$env:EVA_LLM="ollama"; .venv\Scripts\python evaluation\run_experiments.py
```

## Résultats de la campagne (27/11/2026 : 79 épisodes, 37 attaques, 42 non-attaques)

37 attaques (14 Eclipse, 11 DoS transactions, 12 DoS connexions) et 42 non-attaques
(36 anomalies bénignes + 6 runs normaux). Détail complet : `results/comparaison.md`.

| Système (z-score) | Precision | Recall | F1 | FPR | Délai moyen |
|---|---|---|---|---|---|
| B1 : ML seul | 0,50 | 1,00 | 0,67 | 0,88 | 9 s |
| B2 : ML + LLM/RAG | 0,50 | 1,00 | 0,67 | 0,88 | 9 s |
| **EVA-Guard** | **0,95** | **1,00** | **0,97** | **0,05** | 34 s |

En bref :
- B1 et B2 crient « attaque » sur 37 des 42 non-attaques. **EVA-Guard n'en confirme que 2**, et rate 0 attaque.
- Le prix : EVA-Guard décide en 34 s, contre 9 s pour B1 (il attend des preuves sur 2 fenêtres).
- Ce tableau est en **mode règles** (sans LLM) : B2 = B1. Les résultats avec un vrai LLM sont plus bas.
- Isolation Forest comme détecteur : B1 fait moins de fausses alarmes (FPR 0,17), mais rate 11 attaques ;
  EVA-Guard derrière lui ne fait plus aucune fausse alarme (FPR 0), mais rate 17 attaques (Recall 0,54) :
  il ne peut pas confirmer ce que le ML n'a pas vu.

Ablation (z-score) :
- Sans P2P : EVA-Guard ne confirme presque plus rien (Recall 0,03) → source **indispensable**.
- Sans CHAIN : Recall 0,62 (les Eclipses ont besoin du retard de sync). Sans SYS : Recall 0,86.
- k = 2 : 7 fausses alarmes ; k = 4 : 0 fausse alarme mais 5 attaques ratées → **k = 3 est le bon compromis**.
- Sans persistance : plus rapide (21 s), mais 7 fausses alarmes au lieu de 2 → la persistance est utile.
- Sans RPC : 0 fausse alarme (voir ci-dessous).

### Les 2 fausses alarmes d'EVA-Guard (à expliquer à la soutenance)

Les deux sont des `benign_indexer` (un indexeur légitime, ~10 requêtes RPC/s). EVA-Guard a confirmé
« RPC flood » avec 3 preuves : beaucoup de requêtes RPC, latence RPC haute, et « P2P normal ».
Le problème : « P2P normal » n'est pas une vraie preuve d'attaque, c'est l'absence d'un autre symptôme.
Et on n'a jamais lancé de vrai RPC flood, donc la règle `rpc_flood` n'a jamais été calibrée.
On **ne corrige pas la règle après avoir vu le test** (ce serait tricher avec les données de test) :
on garde ce résultat et on le présente comme une limite, avec la piste de correction
(exiger « méthodes lourdes » ou « erreurs RPC », et un vrai scénario RPC flood).

## Avec un vrai LLM local (Ollama, llama3.1:8b) — `results/comparaison_llm.md`

Même campagne, mêmes 79 épisodes. Le LLM tourne sur notre PC (gratuit, rien ne sort du labo),
température 0, ~400 appels (cache par signature d'alerte, ~2 h 30 au total).

| Système (z-score) | Precision | Recall | F1 | FPR | Délai moyen |
|---|---|---|---|---|---|
| B1 : ML seul | 0,50 | 1,00 | 0,67 | 0,88 | 9 s |
| B2 : ML + LLM/RAG | 0,50 | 1,00 | 0,67 | 0,88 | 9 s |
| **EVA-Guard** | **1,00** | **1,00** | **1,00** | **0,00** | 42 s |

Ce qu'on apprend :

1. **Le LLM seul ne filtre pas les fausses alarmes (B2 = B1).** Il ne répond jamais « normal », et sa confiance
   est toujours ≥ 0,8. Exemples : une maintenance de pairs → « eclipse » (97 fois sur 97) ; une charge CPU →
   « dos_p2p » (138 sur 150). Un petit LLM est trop sûr de lui : c'est pour ça qu'on ne lui laisse pas la décision.
2. **EVA-Guard corrige le LLM** : l'hypothèse est fausse, mais les preuves ne tiennent pas → NON CONFIRMÉE.
   0 fausse alarme sur 42 non-attaques, 0 attaque ratée sur 37.
3. **Les 2 fausses alarmes du mode règles disparaissent**, mais il faut dire pourquoi : pour l'indexeur, le LLM
   demande les preuves RPC (requêtes, méthodes lourdes, erreurs, latence) et **pas** « P2P normal ».
   Il ne reste que 2 preuves vraies, d'une seule source → pas confirmé. C'est le LLM qui a choisi de meilleures
   preuves à vérifier ; la faiblesse de la règle `rpc_flood` (voir plus haut) reste à corriger.
4. **Le RAG est utile** (variante « sans RAG ») : sans les documents, le LLM appelle presque tous les DoS
   transactions « eclipse » (299 fenêtres sur 318, contre 140 avec le RAG). Il cherche alors les mauvaises
   preuves, et EVA-Guard rate les 11 DoS transactions → Recall 0,70 au lieu de 1,00.
5. **Le prix** : EVA-Guard décide en 42 s (34 s en mode règles), parce que le LLM se trompe parfois
   d'hypothèse sur les premières fenêtres.

| Hypothèse correcte du LLM (fenêtres d'attaque) | avec RAG | sans RAG |
|---|---|---|
| Eclipse | 83 % | 99 % |
| DoS connexions | 99 % | 54 % |
| DoS transactions | 56 % | 6 % |

Ablation avec le LLM : sans P2P → Recall 0,03 ; sans CHAIN → 0,65 ; sans SYS → 0,84 ; k = 4 → 0,81 ;
sans persistance → 1 fausse alarme, mais plus rapide (28 s) ; k = 2 et sans RPC → pas de changement.

⚠ Limites : un seul labo, 79 épisodes, un seul petit LLM. Le résultat parfait d'EVA-Guard ne veut pas dire
« zéro erreur partout » : il veut dire que, sur ces données, les preuves ont rattrapé toutes les erreurs du ML et du LLM.
Les réponses du LLM sont gardées dans `data/llm_cache.json` : on peut rejouer ces résultats sans Ollama.
