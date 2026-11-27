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

La variable `EVA_LLM` choisit le LLM :

| `EVA_LLM` | LLM | Coût | Données |
|---|---|---|---|
| `ollama` | **local** avec Ollama (défaut `llama3.1:8b`, autre : `EVA_OLLAMA_MODEL`) | gratuit | rien ne sort du PC |
| `claude` | Claude par l'API (clé dans `ANTHROPIC_API_KEY`, modèle `EVA_LLM_MODEL`, défaut `claude-opus-5-5`) | payant | envoyées à l'API |
| `off` | pas de LLM : **mode règles** (un petit système expert) | gratuit | — |
| `auto` (défaut) | Claude si une clé existe, sinon Ollama s'il tourne, sinon les règles | | |

- Dans les deux modes LLM, le modèle reçoit les documents trouvés par le RAG, et sa sortie est un JSON
  forcé par un schéma (hypothèse, confiance, explication, preuves à vérifier).
- Garde-fou : une hypothèse ou une preuve inconnue renvoyée par le LLM est écartée.
- **Cache** (`data/llm_cache.json`) par « signature » d'alerte : les 3 features les plus anormales et leur niveau
  (< 5σ, 5–10σ, 10–30σ, > 30σ). Deux alertes de même signature reçoivent la même réponse.
  Avec Ollama sur notre PC (RTX 3050 4 Go), un appel prend ~20 s : la signature ramène ~900 appels à ~175.
- Si le LLM ne répond pas (serveur arrêté, pas de clé…), l'agent passe en mode règles. Le reste marche pareil.

Lancer Ollama (déjà installé) puis EVA-Guard avec le LLM local :

```powershell
ollama serve
```

```powershell
$env:EVA_LLM="ollama"; .venv\Scripts\python agents\run.py
```
