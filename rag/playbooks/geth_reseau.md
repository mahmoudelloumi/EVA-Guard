# Fiche — Fonctionnement d'un nœud Geth (rappels utiles)

## Pairs et slots
Un nœud Geth accepte au plus maxpeers pairs. Par défaut, environ un tiers des slots est réservé
aux connexions sortantes (le nœud choisit ses pairs) et le reste aux connexions entrantes.
Un attaquant qui veut éclipser un nœud doit occuper les slots entrants et empêcher les sortants
d'atteindre des pairs honnêtes.

## Découverte (discv4) et devp2p
Les nœuds se trouvent avec le protocole de découverte (table de Kademlia), puis ouvrent une connexion
RLPx chiffrée. Le protocole eth échange les blocs, les en-têtes et les transactions.

## Synchronisation
Un nœud suit la chaîne de ses pairs. S'il ne reçoit plus de blocs, sa hauteur se bloque.
Comparer sa hauteur à celle d'un nœud de référence indépendant permet de mesurer le retard de synchronisation.

## Txpool
La txpool garde les transactions en attente (pending) et futures (queued). Un flood de transactions la remplit.

## RPC
L'interface JSON-RPC (port 8545) sert aux applications. Les méthodes eth_getLogs, eth_call et debug_*
sont coûteuses pour le nœud.
