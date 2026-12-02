# EVA-Guard : détection et confirmation agentiques des attaques sur un nœud Ethereum

Mini-projet Blockchain — ENIS, Génie Informatique

Réalisé par : **Mahmoud Elloumi**, **Amin Frikha**, **Donia Bahloul**, **Ahmed Jallouli**

27 novembre 2026

## Résumé

Une alarme n'est pas une preuve. Les détecteurs d'anomalies basés sur le Machine Learning (ML) font beaucoup de fausses alarmes : une simple maintenance ressemble à une attaque. EVA-Guard est un prototype qui surveille un nœud Ethereum, détecte une anomalie, demande à un LLM une hypothèse d'attaque, puis confirme ou rejette cette hypothèse avec des preuves venant de plusieurs sources (réseau P2P, blockchain, système, RPC).

Nous l'avons testé dans un réseau Ethereum privé (Geth, Docker) sur 79 épisodes : 37 attaques (Eclipse, DoS par flooding P2P) et 42 situations non malveillantes, dont 36 anomalies bénignes faites pour piéger le détecteur. Le ML seul déclenche une alarme sur 37 des 42 situations non malveillantes (taux de faux positifs 0,88). Ajouter un LLM ne change rien (0,88). EVA-Guard descend à 0 fausse alarme, sans rater aucune attaque. Le prix est un délai de décision plus long : 42 s au lieu de 9 s.

## 1. Introduction et problématique

Les nœuds Ethereum peuvent être attaqués par le réseau. Ces attaques touchent leur disponibilité, leurs connexions P2P ou leur synchronisation. Les solutions récentes combinent le monitoring, le ML et, depuis peu, les LLM. Mais elles s'arrêtent souvent à la détection : une anomalie détectée est traitée comme une attaque.

Or une anomalie peut avoir une cause normale : un redémarrage, une maintenance, un pic de transactions légitimes. Si l'outil alerte à chaque fois, les opérateurs finissent par ignorer ses alertes.

**Problématique.** Comment concevoir un système agentique qui surveille un nœud Ethereum, détecte une anomalie, interprète le scénario probable, et confirme l'attaque seulement avec des preuves de plusieurs sources ?

**Idée directrice.** On sépare deux étapes : la détection (« quelque chose est anormal ») et la confirmation (« c'est bien une attaque, voici les preuves »). Une alerte du ML ou du LLM reste une hypothèse tant que des indicateurs indépendants ne la confirment pas.

**Objectifs.**

1. Surveiller un nœud Ethereum avec plusieurs sources de données.
2. Détecter automatiquement un comportement anormal.
3. Interpréter l'anomalie avec un LLM aidé par un RAG.
4. Coordonner plusieurs agents spécialisés.
5. Confirmer ou rejeter l'hypothèse avec un paquet de preuves.
6. Présenter une décision explicable dans une interface simple.

Le périmètre couvre deux attaques obligatoires : Eclipse et DoS par flooding P2P. Le RPC flooding, optionnel, n'a pas été réalisé comme attaque.

## 2. Contexte : nœud Ethereum et attaques étudiées

**Nœud et pairs.** Un nœud Ethereum est un ordinateur qui garde une copie de la blockchain. Il reçoit les nouveaux blocs et les transactions de ses voisins directs, appelés ses **pairs**, par un réseau pair-à-pair (P2P) sans serveur central. Un nœud en bonne santé a des pairs variés et honnêtes, et suit la tête de la chaîne sans retard.

**RPC.** Les applications parlent au nœud par son interface RPC (JSON-RPC) : lire un solde, envoyer une transaction, chercher des logs.

**Attaque Eclipse.** L'attaquant prend toutes les places de connexion de la victime avec des nœuds qu'il contrôle (nœuds Sybil). La victime est isolée du réseau honnête : elle ne voit que ce que l'attaquant lui montre. Elle peut alors rater des blocs ou recevoir une vue fausse de la chaîne. Le piège : le nombre de pairs reste normal, ce sont leurs identités qui changent.

**DoS par flooding P2P.** L'attaquant surcharge la victime par le réseau P2P. Nous étudions deux variantes : un flood de transactions valides (la mempool déborde, le CPU monte) et un flood de connexions (des milliers de handshakes RLPx chiffrés). Le nœud devient lent ou indisponible.

**Anomalies bénignes.** Certaines situations normales ressemblent à ces attaques. Une maintenance de pairs fait chuter le nombre de pairs, comme une Eclipse. Un pic de transactions légitimes ou une tâche lourde sur la machine ressemblent à un DoS. Un bon système doit les distinguer des vraies attaques.

## 3. Positionnement par rapport à l'existant

Aucun des trois travaux de référence ne confirme une alerte par des preuves indépendantes sur un nœud Ethereum : c'est l'apport d'EVA-Guard.

| Travail | Idée principale | Limite | Apport d'EVA-Guard |
| --- | --- | --- | --- |
| eX-NIDS (2026) | NIDS + LLM + CTI pour expliquer les alertes | Ne cible pas Ethereum ; pas de confirmation indépendante | Adaptation à Ethereum, corrélation multi-source, confirmation agentique |
| Rehman et al. (2026) | Détection robuste de l'attaque Eclipse (réseau + ML) | Une seule attaque | Corrélation P2P + système + impact observable, avec un LLM |
| Rosa-Bilbao et al. (2025) | Monitoring temps réel par Complex Event Processing | Pas de raisonnement LLM agentique | Raisonnement, RAG et confirmation explicable |

Référence complémentaire : BLAD-eLLM (2026), très proche du sujet (eBPF + LLM fine-tuné + RAG). Son texte intégral n'est pas librement accessible.

## 4. Architecture d'EVA-Guard

Cinq agents s'enchaînent : le ML détecte, le LLM propose, la corrélation teste et la règle fixe décide.

![Architecture d'EVA-Guard : 5 agents reliés par LangGraph](schemas/7_architecture_agents.png)

La corrélation relit les mesures collectées (flèche à gauche) : elle ne croit pas le LLM sur parole. B1 s'arrête après l'agent 1, B2 après l'agent 2 ; EVA-Guard va jusqu'à la règle.

## 5. Le laboratoire expérimental

Toutes les expériences tournent dans un réseau Ethereum privé, isolé dans Docker sur notre machine. Aucune attaque ne touche le réseau principal (mainnet), un testnet public ou un nœud qui ne nous appartient pas.

- **Client et consensus :** Geth v1.13.15 en mode Clique (Proof of Authority), chainId 1337, un bloc toutes les 5 s.
- **Nœuds :** 1 signer (il produit les blocs), 1 nœud de référence (il donne la hauteur réelle de la chaîne), 3 nœuds honnêtes et 1 nœud victime, le nœud surveillé.
- **Attaquants :** 10 nœuds Geth, démarrés seulement pendant les attaques.
- **Réseaux Docker séparés :** honest_net (nœuds honnêtes), attack_net (attaquants) et monitor_net (supervision). La victime est sur les trois.
- **Limites de la victime :** 10 pairs au maximum, dont 7 connexions entrantes au plus.
- **Sécurité :** tous les ports sont publiés seulement sur 127.0.0.1 ; l'option `--netrestrict` limite les connexions P2P aux réseaux du labo ; les clés générées ne sont jamais publiées.
- **Supervision :** Prometheus et Grafana (8 panneaux) pour voir les métriques en direct.

Un générateur de trafic produit une activité normale variable : environ 0,5 transaction par seconde et 3 requêtes RPC de lecture par seconde.

## 6. Collecte multi-source

Toutes les 10 s, un collecteur Python écrit une « fenêtre » : une ligne de 28 mesures de la victime, venant de 4 sources indépendantes. Chaque ligne porte aussi son contexte (run, scénario, intensité, phase, label).

| Source | Origine des données | Mesures principales |
| --- | --- | --- |
| P2P | API admin de Geth et compteurs P2P | nombre de pairs, % de pairs honnêtes connus, pairs inconnus, pairs ajoutés / retirés, connexions entrantes par seconde, trafic P2P entrant, transactions en attente (mempool) |
| CHAIN | victime comparée au nœud de référence | retard de synchronisation (blocs), secondes depuis le dernier bloc, temps d'import d'un bloc, victime joignable |
| SYS | statistiques du conteneur Docker | CPU (%), mémoire (Mo), trafic réseau |
| RPC | proxy RPC placé devant la victime | requêtes par seconde, latence p50 / p95, taux d'erreurs, part de méthodes lourdes (eth_getLogs, eth_call…) |

Le proxy RPC (aiohttp) voit chaque requête sans modifier le nœud. Le % de pairs honnêtes est calculé avec la liste des identités (enodes) des nœuds honnêtes connus du labo. Les métriques sont aussi exportées vers Prometheus pour les tableaux de bord.

## 7. Protocole expérimental

Un **run** joue un scénario en 3 phases : `pre` (normal, 90 s), `active` (attaque ou anomalie, 150 s) et `post` (récupération, 120 s). Chaque run est enregistré dans `data/labels.csv` avec ses horaires. Avant chaque run, le lanceur vérifie que la victime est saine (au moins 3 pairs honnêtes, retard d'au plus 1 bloc) et la répare sinon. Ces fenêtres de remise en état sont marquées `preparation` et exclues de l'apprentissage et de l'évaluation.

| Scénario | Type | Ce qui se passe | Épisodes |
| --- | --- | --- | --- |
| Eclipse (4, 6, 10 attaquants) | attaque | les attaquants prennent les places, puis la victime est coupée du réseau honnête | 14 |
| DoS transactions (faible, moyenne, forte) | attaque | flood de transactions valides par P2P, de ~30 à ~500 tx/s | 11 |
| DoS connexions (faible, moyenne, forte) | attaque | handshakes RLPx en boucle (devp2p rlpx ping), jusqu'à ~210 par seconde | 12 |
| Maintenance des pairs | bénin | 3 nœuds honnêtes s'arrêtent 30 s | 8 |
| Maintenance de la victime | bénin | la victime s'arrête 30 s | 7 |
| Pic de transactions | bénin | ~10 tx/s légitimes | 7 |
| Charge CPU | bénin | tâche lourde sur 2 cœurs de la machine | 7 |
| Indexeur | bénin | lecture intensive de logs par RPC, 2 à 5 requêtes par seconde | 7 |
| Normal | normal | rien | 6 |

La campagne principale a enchaîné 66 runs dans un ordre aléatoire (graine fixe 2026) pendant une nuit. Les 66 runs ont tous été terminés ; un seul, interrompu par un arrêt du PC, a été refait. Avec les runs de mise au point valides, le jeu de données compte 2 990 fenêtres utilisables (environ 8 h 20) et **79 épisodes** : 37 attaques et 42 non-attaques (36 pièges et 6 runs normaux). Un de ces épisodes, un ancien test de pic de transactions, n'a pas de ligne dans `data/labels.csv`. Les runs défectueux (ancienne version d'une attaque, run interrompu par un arrêt du PC, labo mal remis en état) ne sont pas effacés : ils sont listés avec leur raison dans `data/runs_exclus.csv`.

Mesures observées pendant les attaques :

- **Eclipse (10 attaquants) :** pairs honnêtes de 100 % à 0 % en ~40 s, retard de synchronisation qui monte de 2 blocs toutes les 10 s, CPU normal.
- **DoS transactions (forte) :** mempool jusqu'à ~4 400 transactions, trafic P2P entrant médian de ~105 000 octets/s (~430 en temps normal), CPU médian ~30 % (~87 % en intensité moyenne).
- **DoS connexions (forte) :** ~194 connexions entrantes par seconde en médiane (223 au maximum), CPU médian ~45 % (54 % au maximum), latence RPC p95 médiane ~8,6 ms.

## 8. Détection par Machine Learning

L'agent Détection compare chaque fenêtre à une **baseline** du comportement normal. Elle est calculée sur 1 170 fenêtres normales et saines (au moins 3 pairs honnêtes, retard d'au plus 2 blocs), avec des statistiques robustes : la médiane et l'écart absolu médian (MAD × 1,4826). Ces statistiques résistent mieux aux valeurs extrêmes que la moyenne et l'écart-type.

Deux détecteurs sont comparés :

- **z-score** (détecteur par défaut) : alerte si une des 18 mesures surveillées s'éloigne d'au moins 3 écarts-types de la normale. Il est rapide et très sensible.
- **Isolation Forest** (non supervisé, 300 arbres) : entraîné seulement sur des fenêtres normales ; seuil au 99e percentile du score normal.

Deux modèles supervisés (XGBoost, Random Forest) servent de référence de classification : normal, eclipse ou dos_p2p.

**Validation sans fuite de données.** Nous utilisons une validation croisée à 5 plis groupée par run (GroupKFold) : un run entier est soit dans l'apprentissage, soit dans le test. Sinon, des fenêtres voisines du même run seraient des deux côtés, et les scores seraient trop beaux.

| Modèle | Résultat (2 990 fenêtres, 165 groupes) |
| --- | --- |
| Isolation Forest | précision 0,68 ; rappel 0,22 par fenêtre ; alerte sur 1,5 % des fenêtres normales |
| Random Forest | F1 macro 0,97 (dos_p2p 0,97 ; eclipse 0,95 ; normal 1,00) |
| XGBoost | F1 macro 0,97 (dos_p2p 0,97 ; eclipse 0,95 ; normal 1,00) |

Les modèles supervisés sont très bons, mais ils ne reconnaissent que les attaques déjà vues. L'Isolation Forest n'a jamais vu d'attaque : son rappel par fenêtre est faible, car les attaques faibles et les premières secondes d'une attaque ressemblent au normal.

## 9. Interprétation, corrélation et confirmation

**Interprétation (LLM + RAG).** Quand le ML alerte, l'agent Interprétation propose une hypothèse : eclipse, dos_p2p, rpc_flood ou normal. Il répond en JSON imposé par un schéma : hypothèse, confiance (0 à 1), explication courte et preuves à vérifier. Le LLM est **Llama 3.1 8B**, exécuté en local avec Ollama : il est gratuit et aucune donnée ne sort du labo. Le code accepte aussi l'API Claude, ou un mode « règles » sans LLM.

Le **RAG** donne au LLM les 4 passages les plus utiles de nos fiches (Eclipse, DoS P2P, RPC flood, anomalies bénignes, fonctionnement de Geth), trouvés par similarité TF-IDF. Un garde-fou rejette toute hypothèse ou preuve inconnue. Les réponses sont mises en cache par signature d'alerte (les 3 mesures les plus anormales et leur niveau) : environ 400 appels au lieu de 1 800.

**Corrélation.** L'agent Corrélation teste chaque preuve demandée sur les vraies mesures, par rapport à la baseline.

| Hypothèse | Preuves possibles (source) |
| --- | --- |
| eclipse | pairs honnêtes < 20 % (P2P) ; au moins 3 pairs inconnus (P2P) ; churn des pairs (P2P) ; retard de synchronisation > 3 blocs (CHAIN) ; plus de 15 s sans nouveau bloc (CHAIN) |
| dos_p2p | trafic P2P entrant anormal (P2P) ; mempool pleine (P2P) ; connexions entrantes anormales (P2P) ; CPU élevé (SYS) ; latence RPC doublée (RPC) ; import de bloc lent (CHAIN) |
| rpc_flood | requêtes RPC anormales (RPC) ; plus de 50 % de méthodes lourdes (RPC) ; plus de 5 % d'erreurs (RPC) ; latence RPC haute (RPC) ; trafic P2P normal (P2P) |

**Confirmation (règle fixe).** L'attaque est **CONFIRMÉE** seulement si :

1. au moins **k = 3 preuves** sont vraies ;
2. elles viennent d'au moins **2 sources** différentes ;
3. chaque preuve est vraie sur **2 fenêtres de suite** (persistance de 20 s).

Sinon, la décision est **NON CONFIRMÉE**. Le LLM propose et explique ; il ne confirme jamais une attaque. Une alerte ouvre un incident suivi pendant 6 fenêtres (1 minute), pour laisser aux preuves le temps d'apparaître.

**Restitution.** L'agent Rapport produit le titre, la décision, l'explication du LLM, le tableau des preuves et des recommandations. Un tableau de bord Streamlit affiche l'état en direct, la chronologie des alertes et le détail de chaque incident. Les 5 agents sont reliés par un graphe LangGraph.

## 10. Résultats

EVA-Guard supprime toutes les fausses alarmes sans rater d'attaque ; le LLM seul n'en supprime aucune. Les trois systèmes sont rejoués sur les mêmes 79 épisodes, avec le détecteur z-score et le LLM local. Un épisode d'attaque est détecté si au moins une fenêtre des phases active ou post est déclarée « attaque ». Le délai est mesuré depuis le début de la phase active. Le type d'attaque confirmé n'entre pas dans le score : il est juste pour 36 attaques sur 37 (une Eclipse a d'abord été confirmée comme DoS). Le délai moyen d'EVA-Guard est de 15 s pour le DoS connexions, 44 s pour le DoS transactions et 65 s pour l'Eclipse (126 s au maximum).

- **B1 :** ML seul (chaque alerte = attaque).
- **B2 :** ML + LLM/RAG (attaque si le LLM propose une attaque avec une confiance > 0,5).
- **EVA-Guard :** ML + LLM/RAG + preuves + règle fixe.

| Système | Attaques trouvées | Fausses alarmes | Précision | Rappel | F1 | Taux de faux positifs | Délai moyen |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B1 : ML seul | 37 / 37 | 37 / 42 | 0,50 | 1,00 | 0,67 | 0,88 | 9 s |
| B2 : ML + LLM/RAG | 37 / 37 | 37 / 42 | 0,50 | 1,00 | 0,67 | 0,88 | 9 s |
| **EVA-Guard** | **37 / 37** | **0 / 42** | **1,00** | **1,00** | **1,00** | **0,00** | 42 s |

Sans LLM (mode règles), EVA-Guard obtient une précision de 0,95 et 2 fausses alarmes, en 34 s. Avec l'Isolation Forest comme détecteur, B1 n'a que 7 fausses alarmes mais rate 11 attaques ; EVA-Guard garde 0 fausse alarme mais son rappel tombe à 0,57, car il ne peut pas confirmer ce que le ML n'a pas vu.

**Le LLM seul est trop sûr de lui.** Il ne répond jamais « normal » et sa confiance vaut toujours au moins 0,8. Une maintenance de pairs devient « eclipse » dans 97 fenêtres sur 97 (8 signatures d'alerte différentes, car les réponses sont en cache) ; une charge CPU devient « dos_p2p » dans 138 sur 150. C'est pourquoi B2 ne filtre rien. Ensuite, les preuves ne tiennent pas (par exemple, les pairs restants sont 100 % honnêtes) et EVA-Guard répond NON CONFIRMÉE.

### Étude ablative

On retire une pièce à la fois pour mesurer son utilité (EVA-Guard, z-score, LLM local).

| Variante | Rappel | Fausses alarmes | F1 | Délai moyen |
| --- | --- | --- | --- | --- |
| Référence (k = 3, 2 sources, persistance, RAG) | 1,00 | 0 | 1,00 | 42 s |
| Sans source P2P | 0,03 | 0 | 0,05 | 107 s |
| Sans source CHAIN | 0,65 | 0 | 0,79 | 28 s |
| Sans RAG | 0,70 | 0 | 0,83 | 40 s |
| k = 4 preuves | 0,81 | 0 | 0,90 | 71 s |
| Sans source SYS | 0,84 | 0 | 0,91 | 50 s |
| Sans persistance | 1,00 | 1 | 0,99 | 28 s |
| k = 2 preuves | 1,00 | 0 | 1,00 | 35 s |
| Sans source RPC | 1,00 | 0 | 1,00 | 44 s |

La source P2P est indispensable : presque toutes les preuves d'Eclipse et de DoS P2P en viennent. Le RAG compte aussi : sans les fiches, le LLM appelle « eclipse » 299 fenêtres de DoS transactions sur 318 (140 avec le RAG). Il demande alors les mauvaises preuves, et les 11 DoS transactions sont ratés. Avec k = 4, 7 attaques sont ratées ; sans persistance, une fausse alarme réapparaît. En mode règles, k = 2 et l'absence de persistance donnent chacun 7 fausses alarmes : k = 3 avec persistance est le meilleur compromis.

| Hypothèse correcte du LLM (fenêtres d'attaque) | Avec RAG | Sans RAG |
| --- | --- | --- |
| Eclipse | 83 % | 99 % |
| DoS connexions | 99 % | 54 % |
| DoS transactions | 56 % | 6 % |

## 11. Discussion et limites

Les résultats confirment l'idée directrice : la détection et la confirmation sont deux tâches différentes. Le ML trouve vite toutes les attaques, mais il réagit aussi à toute situation inhabituelle. Le LLM ajoute une explication lisible, mais pas de jugement fiable. La règle de preuves multi-sources, simple et explicable, apporte la fiabilité. Le LLM reste utile : il choisit quelles preuves vérifier, et le RAG améliore nettement ce choix.

**Pourquoi les 2 fausses alarmes du mode règles disparaissent avec le LLM.** Dans les deux cas, un indexeur légitime (~10 requêtes RPC par seconde) a été confirmé comme « RPC flood » par 3 preuves : requêtes nombreuses, latence haute et « trafic P2P normal ». Or cette dernière n'est pas une preuve d'attaque, mais l'absence d'un autre symptôme. Le LLM ne l'a pas demandée : il ne restait que 2 preuves d'une seule source, donc pas de confirmation. Cette amélioration vient du choix du LLM, pas d'une correction de la règle. Nous n'avons pas modifié la règle après avoir vu ces résultats, pour ne pas ajuster le système sur ses données de test.

Limites :

- **Un seul labo, 79 épisodes.** Le score parfait d'EVA-Guard dit que, sur ces données, les preuves ont rattrapé toutes les erreurs du ML et du LLM. Il ne garantit pas zéro erreur ailleurs.
- **Un réseau privé simplifié.** Clique, 6 nœuds et un trafic synthétique sont loin du mainnet (Proof of Stake, milliers de pairs, découverte réelle).
- **Un petit LLM.** Llama 3.1 8B se trompe souvent d'hypothèse (56 % de bonnes hypothèses sur le DoS transactions) et ne dit jamais « normal ». Un modèle plus grand reste à tester.
- **Le RAG n'aide pas partout.** Avec les fiches, le LLM reconnaît moins bien l'Eclipse (83 % contre 99 % sans RAG).
- **La règle rpc_flood n'est pas calibrée.** Aucune vraie attaque RPC flood n'a été jouée, et la preuve « trafic P2P normal » est trop faible.
- **Un délai plus long.** EVA-Guard décide en 42 s en moyenne, contre 9 s pour le ML seul, à cause de la persistance et des hypothèses parfois fausses au début.
- **Des seuils fixés à la main.** Les seuils des preuves (20 %, 3 blocs, 15 s…) viennent de nos observations dans le labo.

## 12. Conclusion et perspectives

EVA-Guard montre qu'une alarme ne suffit pas : il faut des preuves. Dans notre labo Ethereum privé, la chaîne ML → LLM + RAG → preuves multi-sources → règle fixe trouve les 37 attaques et ne déclenche aucune fausse alarme sur 42 situations normales ou bénignes. Le ML seul et le ML avec un LLM se trompent sur 37 d'entre elles. Le prix est un délai de décision d'environ 40 s, acceptable pour des attaques qui durent plusieurs minutes.

Perspectives :

1. Jouer une vraie attaque RPC flood et recalibrer la règle rpc_flood (exiger méthodes lourdes ou erreurs RPC).
2. Tester des LLM plus grands (API Claude, autres modèles locaux) et apprendre au LLM à répondre « normal ».
3. Valider sur un réseau plus réaliste : Proof of Stake, plus de nœuds, découverte P2P réelle.
4. Apprendre les seuils des preuves sur une partie des données, et les tester sur une autre.
5. Réduire le délai, par exemple avec une persistance adaptative selon la gravité des preuves.

## Références

1. eX-NIDS (2026) : détection d'intrusion réseau expliquée par LLM et CTI.
2. Rehman et al. (2026) : détection robuste de l'attaque Eclipse sur Ethereum (réseau + ML).
3. Rosa-Bilbao et al. (2025) : monitoring temps réel de blockchain par Complex Event Processing.
4. BLAD-eLLM (2026) : détection d'attaques blockchain par eBPF, LLM fine-tuné et RAG.

Outils utilisés : Go Ethereum (Geth) 1.13.15, Docker, Prometheus, Grafana, scikit-learn, XGBoost, LangGraph, Ollama avec Llama 3.1 8B (Meta), Streamlit.

Code source et données du projet : github.com/mahmoudelloumi/EVA-Guard. Les résultats détaillés sont dans `evaluation/results/comparaison_llm.md` et `evaluation/results/comparaison.md`.
