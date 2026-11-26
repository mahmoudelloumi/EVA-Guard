# Playbook — Eclipse attack sur un nœud Ethereum

## Principe
Dans une Eclipse attack, l'attaquant contrôle toutes les connexions P2P de la victime.
La victime ne parle plus qu'à des nœuds Sybil contrôlés par l'attaquant. Elle est « coupée du monde » :
elle ne reçoit plus les vrais blocs, ou elle reçoit une fausse vue de la chaîne.
Sur Ethereum, Marcus et al. (2018) ont montré qu'une Eclipse est possible avec peu de ressources,
en remplissant la table de découverte et les slots de connexion de la victime.

## Comment l'attaque se déroule
1. L'attaquant prépare des nœuds Sybil (souvent bloqués sur un vieux bloc).
2. Les nœuds Sybil se connectent à la victime et prennent ses slots libres (maxpeers).
3. Les pairs honnêtes sont déconnectés ou ne peuvent plus revenir.
4. La victime ne reçoit plus de nouveaux blocs : sa hauteur se bloque.

## Symptômes observables (preuves)
- Pairs honnêtes connus : la part des pairs honnêtes connus tombe sous 20 %, alors que la victime a encore des pairs.
- Pairs inconnus : plusieurs pairs inconnus apparaissent en même temps (au moins 3).
- Churn P2P : beaucoup de pairs gagnés ou perdus pendant la prise des slots.
- Retard de synchronisation : la hauteur de la victime est en retard de plus de 3 blocs sur un nœud de référence.
- Pas de nouveau bloc : aucun nouveau bloc importé depuis plus de 3 fois la période de bloc (15 s ici).
- Le CPU et la mémoire restent normaux : ce n'est pas une surcharge.

## Différence avec des situations bénignes
- Une maintenance de pairs honnêtes fait baisser le nombre de pairs et crée du churn,
  mais les pairs restants sont honnêtes et il n'y a pas de retard de synchronisation.
- Un redémarrage de la victime crée un court retard, puis la victime se resynchronise avec des pairs honnêtes.
- Un réseau lent augmente la latence mais ne remplace pas les pairs honnêtes par des inconnus.

## Contre-mesures recommandées
- Ajouter des pairs de confiance (static / trusted peers, --bootnodes fiables).
- Augmenter la diversité des pairs sortants (sous-réseaux, pays, clients différents).
- Comparer la tête de chaîne avec une source externe indépendante.
- Relancer la découverte de pairs et retirer les pairs inconnus suspects (admin_removePeer).
