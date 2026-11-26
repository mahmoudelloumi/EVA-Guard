# collector — Collecte multi-source (semaine 4)

Deux programmes à lancer (chacun dans son terminal, depuis la racine du repo) :

```bash
.venv\Scripts\python collector\rpc_proxy.py
```

```bash
.venv\Scripts\python collector\collector.py
```

## `rpc_proxy.py` : le proxy RPC

Les applications appellent la victime sur `127.0.0.1:8545`. Le proxy transmet à la victime
(`127.0.0.1:18545`) et note chaque requête : méthode, durée, erreur.
Le collecteur lit les statistiques sur `http://127.0.0.1:8545/__stats` toutes les 10 s.

## `collector.py` : le collecteur

Toutes les 10 s (une **fenêtre**), il écrit **une ligne** dans `data/raw/collect_<date>.csv`
et publie les mêmes valeurs pour Prometheus/Grafana (`127.0.0.1:9101/metrics`).

### Les features

| Source | Feature | Signification |
|---|---|---|
| P2P | `peers`, `peers_inbound` | nombre de pairs (dont entrants) |
| P2P | `peer_subnets` | nombre de sous-réseaux /24 différents (diversité) |
| P2P | `known_honest_ratio` | % de pairs qui sont des nœuds honnêtes connus |
| P2P | `unknown_peers` | pairs inconnus |
| P2P | `peers_added`, `peers_removed` | churn : pairs gagnés / perdus depuis la fenêtre précédente |
| P2P | `p2p_dials_rate`, `p2p_serves_rate` | connexions sortantes / entrantes par seconde |
| P2P | `p2p_ingress_bps`, `p2p_egress_bps` | trafic P2P (octets/s) |
| P2P | `txpool_pending`, `txpool_queued` | transactions en attente (mempool) |
| CHAÎNE | `height_victim`, `height_ref` | hauteur de bloc de la victime et du nœud référence |
| CHAÎNE | `sync_lag` | retard = référence − victime (en blocs) |
| CHAÎNE | `secs_since_block` | secondes depuis le dernier nouveau bloc |
| CHAÎNE | `block_import_ms` | durée médiane d'import d'un bloc |
| CHAÎNE | `victim_up` | 1 si la victime répond, 0 sinon |
| SYSTÈME | `cpu_pct`, `mem_mb` | CPU et RAM du conteneur de la victime |
| SYSTÈME | `net_rx_bps`, `net_tx_bps` | trafic réseau total du conteneur |
| RPC | `rpc_rps` | requêtes RPC par seconde |
| RPC | `rpc_p50_ms`, `rpc_p95_ms` | latence médiane et p95 |
| RPC | `rpc_error_rate` | taux d'erreurs |
| RPC | `rpc_heavy_ratio` | part des méthodes lourdes (`eth_getLogs`, `eth_call`, `debug_*`) |

### Colonnes de contexte (pour les labels)

`timestamp`, `ts`, `run_id`, `scenario`, `intensity`, `phase` (`pre` / `active` / `post`),
`label` (`normal`, `eclipse`, `dos_p2p`, `rpc_flood`) et `is_attack` (0/1).

Elles viennent du fichier `data/raw/context.json`, écrit par les scripts d'expérience.
Sans ce fichier : `scenario = normal`.
