"""
Agent 4 — CONFIRMATION : la RÈGLE FIXE décide.

CONFIRMÉE si :
  - au moins K = 3 preuves vraies,
  - venant d'au moins 2 sources différentes (P2P, CHAIN, SYS, RPC),
  - et vraies sur 2 fenêtres consécutives (déjà vérifié par l'agent Corrélation).
Sinon : NON CONFIRMÉE (« anomalie à surveiller »).

Le LLM ne participe pas à cette décision : il ne peut donc pas « halluciner » une confirmation.
"""

K_PREUVES = 3
MIN_SOURCES = 2


def confirm(hypothese: str, paquet, k=K_PREUVES, min_sources=MIN_SOURCES):
    vraies = [p for p in paquet if p["vraie"]]
    sources = sorted({p["source"] for p in vraies})
    ok = hypothese not in ("normal", None) and len(vraies) >= k and len(sources) >= min_sources
    return {
        "decision": "CONFIRMÉE" if ok else "NON CONFIRMÉE",
        "attaque": hypothese if ok else None,
        "preuves_vraies": len(vraies),
        "preuves_total": len(paquet),
        "sources": sources,
        "regle": f">= {k} preuves vraies, >= {min_sources} sources, 2 fenêtres de suite",
        "score": round(len(vraies) / len(paquet), 2) if paquet else 0.0,
    }
