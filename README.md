# EVA-Guard

Détection et confirmation agentiques des attaques sur un nœud Ethereum.
Mini-projet — matière Blockchain.

## L'idée

- Le **ML** voit une anomalie : c'est une **alerte**, pas une preuve.
- Le **LLM + RAG** propose une explication (« c'est une Eclipse ? ») : c'est une **hypothèse**.
- Les **agents** mesurent des preuves dans plusieurs sources : P2P, chaîne, système, RPC.
- Une **règle fixe** décide : CONFIRMÉE si au moins 3 preuves vraies, venant d'au moins 2 sources,
  sur 2 fenêtres de suite. Sinon : NON CONFIRMÉE.

Le LLM propose et explique. Les outils mesurent. La règle décide.

## ⚠ Règle d'or (éthique)

Toutes les attaques tournent **uniquement** dans le réseau Docker isolé du labo.
Jamais sur mainnet, jamais sur un testnet public, jamais sur un nœud qui n'est pas à nous.

## Démarrage rapide

Il faut : Docker Desktop (avec WSL2) et Python 3.12.

### 1. Environnement Python (une seule fois)

```bash
py -3.12 -m venv .venv
```

```bash
.venv\Scripts\python -m pip install -r requirements.txt
```

### 2. Réseau Ethereum + monitoring

```bash
.venv\Scripts\python infra\setup.py
```

```bash
docker compose -f infra/docker-compose.yml up -d
```

```bash
.venv\Scripts\python infra\check_network.py
```

### 3. Collecte + trafic normal (3 terminaux)

```bash
.venv\Scripts\python collector\rpc_proxy.py
```

```bash
.venv\Scripts\python collector\collector.py
```

```bash
.venv\Scripts\python traffic\generator.py
```

### 4. EVA-Guard : les agents + le dashboard (2 terminaux)

```bash
.venv\Scripts\python agents\run.py
```

```bash
.venv\Scripts\streamlit run dashboard\app.py
```

### 5. Lancer une attaque ou une anomalie bénigne

```bash
.venv\Scripts\python attacks\run_scenario.py eclipse
```

```bash
.venv\Scripts\python attacks\run_scenario.py benign_restart_peers
```

### Les adresses utiles

| Quoi | Adresse |
|---|---|
| **Dashboard EVA-Guard** | http://localhost:8501 |
| Grafana (courbes en direct) | http://127.0.0.1:3000 |
| Prometheus | http://127.0.0.1:9090 |
| RPC de la victime (via le proxy) | http://127.0.0.1:8545 |

Plus de détails : [infra/README.md](infra/README.md), [collector/README.md](collector/README.md).

## Structure du repo

| Dossier | Contenu | Semaine |
|---|---|---|
| `infra/` | réseau Ethereum privé (Docker Compose, Clique), monitoring | 3–5 |
| `collector/` | collecteurs P2P, chaîne, système, proxy RPC | 4 |
| `traffic/` | générateur de trafic normal | 5 |
| `attacks/` | Eclipse, DoS P2P, RPC flood (option), anomalies bénignes | 6–8 |
| `data/` | dataset (fenêtres de 10 s) + labels + datasheet | 8 |
| `detection/` | features + modèles ML (Baseline 1) | 9–10 |
| `rag/` | corpus, playbooks, index (Baseline 2) | 11 |
| `agents/` | les 5 agents (LangGraph) | 11–13 |
| `dashboard/` | app Streamlit | 14 |
| `evaluation/` | expériences, métriques, ablation | 15 |
| `docs/` | cahier des charges, plan, schémas, rapport | — |

## Avancement

- [x] Semaine 3 : réseau privé Docker (signer + 4 honnêtes + victime), blocs toutes les 5 s
- [x] Semaine 4 : Prometheus + Grafana, proxy RPC, collecteur multi-source (fenêtres de 10 s), format du dataset
- [x] Semaine 5 (en partie) : générateur de trafic normal
- [x] Semaine 6 : 10 nœuds attaquants (attack_net) + attaque Eclipse reproductible
- [x] Semaine 8 (en partie) : anomalies bénignes + lanceur d'expériences avec labels
- [x] Semaines 11–14 (version 1) : RAG (playbooks), 5 agents LangGraph, règle de confirmation, dashboard Streamlit
- [x] **Squelette bout en bout** : Eclipse → CONFIRMÉE ; maintenance bénigne → NON CONFIRMÉE (B1 et B2 se trompent)
- [x] Semaine 7 : DoS par flooding P2P (transactions + connexions, 3 intensités) + remise en état automatique du labo
- [x] Semaines 9–10 : Isolation Forest + XGBoost + Random Forest, validation croisée par run
- [x] Semaine 15 : `evaluation/run_experiments.py` (B1 / B2 / EVA-Guard + ablation)
- [x] Campagne d'une nuit : 66 runs, **79 épisodes** → EVA-Guard : Recall 1,00, FPR 0,05 (B1 : FPR 0,88)
- [x] Vrai LLM **local** (Ollama, llama3.1:8b, gratuit) : B2 = B1 (le LLM seul est trop sûr de lui) ; EVA-Guard : Recall 1,00, FPR 0,00 ; sans RAG : Recall 0,70
- [ ] Rapport + soutenance
