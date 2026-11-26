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

## Volume actuel (26/11/2026)

~440 fenêtres (~1 h 15), 11 épisodes valides : 2 Eclipse, 2 DoS transactions (forte, faible),
3 DoS connexions (faible, moyenne, forte), 2 maintenances de pairs, 1 pic de transactions, 1 charge CPU.
Le plan vise plus : ≥ 2 h de normal, 15–20 runs par attaque, ~10 runs par anomalie bénigne.
