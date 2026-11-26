# Playbook — RPC flooding / abuse

## Principe
L'attaquant envoie un très grand nombre de requêtes JSON-RPC au port 8545 du nœud,
souvent des requêtes lourdes : eth_getLogs sur une grande plage de blocs, eth_call, debug_traceTransaction.
Le nœud passe son temps à répondre, et les vrais utilisateurs attendent.

## Symptômes observables (preuves)
- Requêtes RPC par seconde au-dessus de la normale (moyenne + 3 écarts-types).
- Méthodes lourdes dominantes : plus de 50 % des requêtes sont eth_getLogs, eth_call ou debug_*.
- Erreurs ou timeouts RPC au-dessus de 5 %.
- Latence RPC p95 supérieure à 2 fois la normale.
- Le trafic P2P reste normal : c'est la contre-preuve qui distingue un RPC flood d'un DoS P2P.

## Différence avec des situations bénignes
- Un indexeur légitime fait aussi beaucoup de eth_getLogs, mais à un rythme raisonnable,
  sans erreurs et sans dégrader fortement la latence.

## Contre-mesures recommandées
- Ne pas exposer le RPC publiquement (écouter seulement sur localhost ou un réseau privé).
- Rate limiting (nginx), authentification (JWT, clé d'API).
- Désactiver les méthodes lourdes (debug_*) et limiter la plage de eth_getLogs.
