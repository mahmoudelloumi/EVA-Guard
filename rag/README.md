# rag — Base de connaissances de l'agent Interprétation (semaine 11)

- `playbooks/` : une fiche par attaque (symptômes, preuves, contre-mesures) + les anomalies bénignes + des rappels sur Geth.
  Ce sont les documents les plus utiles pour le RAG.
- `corpus/` : ajoute ici tes résumés des articles (eX-NIDS, Rehman et al., Rosa-Bilbao et al., Marcus et al. 2018…)
  au format Markdown (`## Section` pour découper).
- `retriever.py` : la recherche. Les documents sont découpés par section (`##`) et on garde les plus proches
  de la question avec TF-IDF (scikit-learn). C'est simple et local : pas de GPU, pas de téléchargement.

Tester une recherche :

```bash
.venv\Scripts\python rag\retriever.py pairs inconnus retard de synchronisation
```
