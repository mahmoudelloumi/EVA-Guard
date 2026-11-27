# data — Le dataset EVA-Guard (datasheet)

## Fichiers

| Fichier | Contenu | Dans git ? |
|---|---|---|
| `raw/collect_<date>.csv` | les fenêtres de 10 s écrites par le collecteur | non (gros, à régénérer) |
| `labels.csv` | un run par ligne : scénario, intensité, début de chaque phase | oui |
| `runs_exclus.csv` | runs écartés de l'évaluation, avec la raison | oui |
| `decisions.jsonl`, `replay_decisions.jsonl` | décisions des agents (live / replay) | non |
| `llm_cache.json` | réponses du LLM en cache | non |

## Une ligne = une fenêtre de 10 s

- **Contexte** : `timestamp`, `ts`, `run_id`, `scenario`, `intensity`, `phase` (`pre` / `active` / `post` / `none`),
  `label` (`normal`, `eclipse`, `dos_p2p`, `rpc_flood`), `is_attack`.
- **28 features** en 4 sources (P2P, CHAÎNE, SYSTÈME, RPC) : liste et unités dans [collector/README.md](../collector/README.md).

`label` = l'attaque seulement pendant la phase `active` d'un scénario d'attaque. Sinon `normal`
(les anomalies bénignes sont donc `normal` : ce ne sont pas des attaques).

## Comment les données sont créées

- Fréquence : une fenêtre toutes les 10 s. Geth est lu par RPC et `/debug/metrics/prometheus`,
  le conteneur par `docker stats`, le RPC par le proxy.
- Trafic normal : `traffic/generator.py` (rythme variable, vague de 10 min).
- Un run : 1–2 min `pre` → 2–3 min `active` → 1,5–2 min `post`, lancé par `attacks/run_scenario.py`.
- Remise en état du labo entre les runs (`scenario = preparation`, exclu de l'apprentissage et de l'évaluation).

## Rejouer

Relancer la collecte et les scénarios (voir le README principal), puis :

```bash
.venv\Scripts\python attacks\run_scenario.py eclipse --repeat 5
```

## Volume actuel (27/11/2026, après la campagne d'une nuit)

2 990 fenêtres utilisables (~8 h 20), dont 1 170 fenêtres normales saines pour la baseline.
79 épisodes valides pour l'évaluation :

| Type | Épisodes |
|---|---|
| Eclipse (4, 6, 10 attaquants) | 14 |
| DoS transactions (faible, moyenne, forte) | 11 |
| DoS connexions (faible, moyenne, forte) | 12 |
| Maintenance de pairs / de la victime | 8 / 7 |
| Pic de transactions / charge CPU / indexeur | 7 / 7 / 7 |
| Normal | 6 |

La campagne a été coupée une fois (PC éteint au run 57) : le run interrompu est dans `runs_exclus.csv`,
et la campagne a repris au run 57 (`--start 57`). 66 runs sur 66 ont fini, 0 échec.
