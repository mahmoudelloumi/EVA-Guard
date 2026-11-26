# agents — Les 5 agents d'EVA-Guard (semaines 11–13)

> Le LLM propose · les outils mesurent · la règle décide.

| Agent | Fichier | Entrée | Sortie |
|---|---|---|---|
| 1. Détection | `detection.py` | une fenêtre de 10 s | alerte (z-score ≥ 3 par rapport à la baseline) ou rien |
| 2. Interprétation | `interpretation.py` | l'alerte | hypothèse JSON : type, confiance, explication, preuves à vérifier, documents RAG |
| 3. Corrélation | `correlation.py` | l'hypothèse + l'historique | paquet de preuves mesurées par des fonctions Python |
| 4. Confirmation | `confirmation.py` | le paquet de preuves | CONFIRMÉE / NON CONFIRMÉE (règle fixe) |
| 5. Restitution | `reporting.py` | tout l'état | rapport + recommandations |

`graph.py` relie les agents avec **LangGraph** (un `StateGraph` à 5 nœuds, état partagé).
Si l'agent 1 ne voit pas d'anomalie, le graphe s'arrête tout de suite.

**Suivi d'incident** : une alerte ML ouvre un incident pendant 6 fenêtres (1 min). Pendant ce temps,
les agents 2 à 5 continuent l'enquête même si le ML se tait une fenêtre (sinon la règle de persistance
sur 2 fenêtres ne pourrait jamais être vérifiée avec un détecteur qui sonne de façon intermittente).
B1 ne compte que les vraies alertes ML.

**Détecteur de l'agent 1** : `--detector zscore` (défaut, moyenne + 3σ sur une baseline robuste médiane/MAD)
ou `--detector iforest` (Isolation Forest entraîné par `detection/train.py`).

## La règle de décision

**CONFIRMÉE** si :
- au moins **3 preuves vraies**,
- venant d'au moins **2 sources** différentes (P2P, CHAIN, SYS, RPC),
- et vraies sur **2 fenêtres de suite** (persistance).

Sinon : **NON CONFIRMÉE** (« anomalie à surveiller »).

## Les 3 configurations comparées

| Config | Décide « attaque » quand… |
|---|---|
| **B1** | l'agent 1 lève une alerte (ML seul) |
| **B2** | l'agent 2 propose une attaque avec une confiance > 0,5 (ML + LLM/RAG) |
| **EVA-Guard** | l'agent 4 dit CONFIRMÉE |

## Utilisation

1. Calculer la baseline normale (après au moins quelques dizaines de minutes de trafic normal) :

```bash
.venv\Scripts\python agents\common.py
```

2. Mode **live** (pour la démo et le dashboard) :

```bash
.venv\Scripts\python agents\run.py
```

3. Mode **replay** (rejoue toutes les données enregistrées, affiche le résultat par épisode) :

```bash
.venv\Scripts\python agents\run.py --replay
```

Options d'**ablation** (étude ablative) : `--no-rag`, `--k 2`, `--sources-off SYS,RPC`, `--no-persistence`.

## Le LLM (agent 2)

- Avec une clé API Anthropic (`ANTHROPIC_API_KEY`), l'agent 2 appelle Claude avec les documents trouvés par le RAG.
  La sortie est un JSON garanti par un schéma (structured outputs).
  Le modèle par défaut est `claude-opus-5-5`. Pour un modèle moins cher : `EVA_LLM_MODEL=claude-haiku-5-5`.
- Les réponses sont mises en cache dans `data/llm_cache.json` : rejouer les expériences ne coûte rien de plus.
- Sans clé, sans Internet, ou avec `EVA_LLM=off` : l'agent 2 passe en **mode règles** (un petit système expert).
  Le reste du système marche pareil.
