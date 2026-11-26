# dashboard — Interface Streamlit (semaine 14)

```bash
.venv\Scripts\streamlit run dashboard\app.py
```

Puis ouvrir http://localhost:8501.

- **Bandeau d'état** : ✅ Normal / ⚠️ Anomalie à surveiller (NON CONFIRMÉE) / 🚨 ATTAQUE CONFIRMÉE.
- **En direct** : pairs, % de pairs honnêtes, retard de sync, trafic P2P, CPU, latence RPC,
  et la timeline « qui crie attaque ? » (B1, B2, EVA-Guard). Mise à jour toutes les 5 s.
- **Incident** : la dernière anomalie, étape par étape : alerte → hypothèse du LLM → preuves ✅/❌ → décision → rapport.
- **Résultats** : comparaison B1 / B2 / EVA-Guard (Precision, Recall, F1, FPR, délai), à partir du mode replay.

Le dashboard lit `data/decisions.jsonl` (écrit par `agents/run.py` en mode live)
et `data/replay_decisions.jsonl` (écrit par `agents/run.py --replay`).
