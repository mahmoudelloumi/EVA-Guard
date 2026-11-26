# Fiche — Anomalies bénignes (fausses alertes typiques)

Une anomalie n'est pas une attaque. Ces situations sont normales mais inhabituelles :
un détecteur ML va souvent sonner. Il faut des preuves indépendantes avant de conclure.

## Maintenance ou redémarrage de pairs honnêtes
Le nombre de pairs baisse et il y a du churn. Mais les pairs restants sont des pairs honnêtes connus,
la hauteur de bloc continue d'avancer et il n'y a pas de retard de synchronisation. Ressemble au début d'une Eclipse.

## Redémarrage du nœud surveillé
Le nœud ne répond plus pendant quelques secondes, puis il se reconnecte à ses pairs honnêtes
et rattrape son retard en moins d'une minute. Le retard ne persiste pas.

## Réseau lent
La latence augmente, les blocs arrivent un peu plus tard. Les pairs restent honnêtes. Ressemble à une Eclipse ou à un DoS.

## Pic de transactions légitimes (ex. mint NFT)
La txpool et le trafic P2P montent pendant quelques minutes. La latence RPC et l'import des blocs restent corrects.
Ressemble à un DoS par flood de transactions.

## Charge CPU externe (sauvegarde, tâche planifiée)
Le CPU monte seul. Pas de trafic P2P anormal, pas de txpool pleine. Ressemble à un DoS.

## Indexeur légitime
Beaucoup de eth_getLogs, mais à un rythme raisonnable et sans erreurs. Ressemble à un RPC flood.
