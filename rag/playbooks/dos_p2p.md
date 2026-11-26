# Playbook — DoS par flooding P2P sur un nœud Ethereum

## Principe
L'attaquant envoie beaucoup trop de messages P2P à la victime pour la surcharger.
Deux variantes courantes :
- Flood de transactions : des milliers de transactions valides avec un petit fee arrivent par P2P.
  La txpool se remplit, le CPU et la bande passante montent.
- Flood de connexions : connexions et déconnexions répétées sur le port 30303.
  Chaque handshake RLPx coûte du CPU (chiffrement).
En 2016, Ethereum a subi de vraies attaques DoS qui ont fortement ralenti le réseau.
Des recherches récentes montrent que les clients restent sensibles au message flooding.

## Symptômes observables (preuves)
- Trafic P2P entrant : le débit P2P entrant dépasse la normale (moyenne + 3 écarts-types).
- Txpool : le nombre de transactions en attente dépasse la normale.
- CPU / mémoire : le CPU du nœud dépasse la normale.
- Latence RPC : la latence p95 des requêtes RPC dépasse 2 fois la normale (impact visible pour les utilisateurs).
- Import de blocs plus lent : la durée d'import d'un bloc dépasse 2 fois la normale.
- Connexions : beaucoup de connexions entrantes (serves) ou de pairs qui tombent.

## Différence avec des situations bénignes
- Un pic de transactions légitimes (mint NFT) fait monter la txpool et le trafic P2P,
  mais en général sans dégrader la latence RPC ni l'import des blocs, et pendant peu de temps.
- Une charge CPU externe (sauvegarde, tâche planifiée) fait monter le CPU seul,
  sans trafic P2P anormal ni txpool pleine.

## Contre-mesures recommandées
- Bannir ou retirer les pairs fautifs (admin_removePeer), firewall sur les IP sources.
- Limiter le débit des connexions entrantes (rate limiting).
- Ajuster les limites de la txpool (prix minimum, nombre de slots par compte).
