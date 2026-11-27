# attacks — Attaques et anomalies bénignes (semaines 6–8)

> ⚠ **Règle d'or** : tout se passe dans le labo Docker. Jamais sur mainnet, jamais sur un testnet
> public, jamais sur un nœud qui n'est pas à nous.

## Lancer une expérience

Avant : la collecte doit tourner (proxy RPC + collecteur + trafic normal, voir le README principal).

```bash
.venv\Scripts\python attacks\run_scenario.py eclipse
```

Un **run** = 3 phases : `pre` (normal, 2 min) → `active` (attaque ou anomalie, 3 min) → `post` (récupération, 2 min).
Le collecteur note la phase sur chaque ligne du dataset, et `data/labels.csv` garde la trace de chaque run.

Options utiles : `--pre 60 --active 120 --post 120`, `--attackers 6`, `--repeat 5`, `--list`.

## Grande campagne (une nuit)

```bash
.venv\Scripts\python attacks\campaign.py --dry-run
```

```bash
.venv\Scripts\python attacks\campaign.py
```

66 runs dans un ordre aléatoire (graine fixe), ~7 h 30. Si elle est coupée (PC éteint…), on reprend
au bon run avec `--start N` (le même ordre grâce à la graine), après avoir ajouté le run interrompu dans
`data/runs_exclus.csv`. Le script lance lui-même la collecte et le trafic,
survit aux erreurs et écrit un journal dans `data/campagne_<date>.log`. Ensuite : recalculer la baseline,
réentraîner le ML et lancer l'évaluation (voir `evaluation/README.md`).

## Les scénarios

| Scénario | Type | Ce qui se passe | Signature attendue |
|---|---|---|---|
| `eclipse` | **attaque** | N nœuds Sybil prennent les places, la victime est coupée des honnêtes | pairs honnêtes → 0 %, retard de sync ↑, plus de nouveaux blocs, CPU normal |
| `dos_tx` | **attaque** | flood de transactions valides depuis les attaquants (par P2P) | txpool ↑↑, trafic P2P entrant ↑↑, CPU ↑ |
| `dos_conn` | **attaque** | connexions / déconnexions en boucle (handshakes RLPx) | connexions entrantes/s ↑, churn, CPU ↑ |
| `benign_restart_peers` | bénin | 3 pairs honnêtes en maintenance 30 s | pairs ↓ et churn, mais 100 % honnêtes, pas de retard |
| `benign_restart_victim` | bénin | la victime redémarre | victime injoignable quelques secondes, puis resynchronisation |
| `benign_tx_burst` | bénin | pic de transactions légitimes (~10 tx/s) | txpool ↑, trafic P2P ↑ |
| `benign_cpu` | bénin | une tâche lourde sur la machine | CPU ↑ seulement |
| `benign_indexer` | bénin | un indexeur lit beaucoup de logs | requêtes RPC lourdes ↑, mais rythme raisonnable |
| `normal` | normal | rien | — |

## Ce qu'on a mesuré (Eclipse, 10 attaquants)

| Moment | Pairs | Honnêtes | Retard de sync |
|---|---|---|---|
| avant | 5 | 100 % | 0 |
| attaquants connectés | 10 | 50 % | 0 |
| ~40 s après la coupure | 5–7 | **0 %** | monte de 2 blocs / 10 s |
| après 2 min | 7 | 0 % | 18 blocs |
| récupération (~50 s) | 5 | 100 % | 0 |

La victime accepte au plus **7 pairs entrants** (`maxpeers = 10`, dont 1/3 réservé aux connexions sortantes) :
c'est pour ça qu'on voit 7 attaquants, et pas 10.

## Intensités du DoS (`--intensity`)

| Intensité | `dos_tx` | `dos_conn` |
|---|---|---|
| `faible` | 2 attaquants, ~30 tx/s | 2 boucles de handshakes RLPx |
| `moyenne` | 4 attaquants, ~150 tx/s | 8 boucles |
| `forte` | 6 attaquants, ~500 tx/s | 24 boucles (~210 handshakes/s) |

`dos_conn` utilise `devp2p rlpx ping` (image officielle `ethereum/client-go:alltools`) : chaque ping ouvre une
connexion avec un handshake RLPx chiffré complet et une nouvelle identité de nœud.

Mesuré :
- `dos_tx` forte : txpool 3 → ~5 000, trafic P2P entrant ~450 → ~100 000 octets/s, CPU ~1 % → 20-29 %.
- `dos_conn` forte : ~210 connexions entrantes/s, CPU ~1 % → ~43 %, latence RPC p95 2,4 → ~8 ms.

## Runs écartés

`data/runs_exclus.csv` liste les runs qu'on n'utilise pas dans l'évaluation, avec la raison
(ex. une ancienne version trop faible d'une attaque). On ne les efface pas : c'est plus honnête et traçable.

## Remise en état du labo

Avant chaque run, le lanceur vérifie que la victime est saine (≥ 3 pairs honnêtes, retard ≤ 1 bloc).
Sinon, il la répare. Après un `dos_tx`, il redémarre la victime : elle garde des milliers de transactions
que les autres nœuds n'ont pas (Geth ne réannonce pas une transaction), et ça fausserait les runs suivants.
Ces fenêtres sont marquées `scenario = preparation` : elles ne comptent ni dans la baseline ni dans l'évaluation.

## Les fichiers

- `run_scenario.py` : le lanceur d'expériences (phases + labels)
- `lab.py` : outils communs (Docker, console Geth, contexte)
- `eclipse/eclipse.py` : l'attaque Eclipse en 4 étapes
- `benign/benign.py` : les anomalies bénignes ; `benign/indexer.py` : l'indexeur légitime
- `dos_p2p/dos.py` : DoS par flooding P2P (transactions ou connexions, 3 intensités)
- `rpc_flood/` : optionnel
