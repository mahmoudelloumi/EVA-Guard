"""
Le GRAPHE des 5 agents (LangGraph).

    fenêtre de 10 s
         │
    1. Détection ──(pas d'anomalie)──> FIN (« normal »)
         │ alerte
    2. Interprétation (LLM + RAG) ──> hypothèse
         │
    3. Corrélation (outils Python) ──> paquet de preuves
         │
    4. Confirmation (règle fixe) ──> CONFIRMÉE / NON CONFIRMÉE
         │
    5. Restitution ──> rapport + recommandations

L'état partagé contient aussi les décisions des 2 baselines :
    B1 = alerte ML  => attaque          (aucune vérification)
    B2 = hypothèse LLM (confiance > 0,5) => attaque   (pas de preuves)
"""

import time
from typing import Any, Optional, TypedDict

from langgraph.graph import END, START, StateGraph

from confirmation import confirm
from correlation import correlate
from detection import detect
from interpretation import interpret
from reporting import report


class EtatEVA(TypedDict, total=False):
    window: dict           # la fenêtre actuelle
    history: list          # les dernières fenêtres (la dernière = la fenêtre actuelle)
    baseline: dict
    config: dict           # options d'ablation : sources_off, k, persistance, rag
    alerte: Optional[dict]
    hypothese: Optional[dict]
    preuves: list
    decision: Optional[dict]
    rapport: Optional[dict]
    b1: bool
    b2: bool
    timings: dict


def _t(state, name):
    return {**state.get("timings", {}), name: time.time()}


def node_detection(state: EtatEVA):
    cfg = state.get("config", {})
    alerte = detect(state["window"], state["baseline"], cfg.get("detector", "auto"))
    b1 = alerte is not None
    if alerte is None and cfg.get("incident_ouvert"):
        # Un incident est ouvert (alerte récente) : on continue l'enquête même si le ML se tait
        # une fenêtre. B1 (le ML seul) ne compte que les vraies alertes.
        alerte = {**cfg["incident_ouvert"], "suivi_incident": True}
    return {"alerte": alerte, "b1": b1, "b2": False, "timings": _t(state, "detection")}


def node_interpretation(state: EtatEVA):
    hyp = interpret(state["alerte"], use_rag=state.get("config", {}).get("rag", True))
    # B2 = décision du LLM sur une VRAIE alerte ML (pas sur le suivi d'incident)
    b2 = state["b1"] and hyp["hypothese"] != "normal" and hyp["confiance"] > 0.5
    return {"hypothese": hyp, "b2": b2, "timings": _t(state, "interpretation")}


def node_correlation(state: EtatEVA):
    cfg = state.get("config", {})
    hyp = state["hypothese"]
    paquet = [] if hyp["hypothese"] == "normal" else correlate(
        hyp["hypothese"], hyp.get("preuves_a_verifier"), state["history"], state["baseline"],
        sources_off=cfg.get("sources_off", ()), persistance=cfg.get("persistance", True))
    return {"preuves": paquet, "timings": _t(state, "correlation")}


def node_confirmation(state: EtatEVA):
    cfg = state.get("config", {})
    dec = confirm(state["hypothese"]["hypothese"], state["preuves"], k=cfg.get("k", 3), min_sources=cfg.get("min_sources", 2))
    return {"decision": dec, "timings": _t(state, "confirmation")}


def node_restitution(state: EtatEVA):
    return {"rapport": report(state), "timings": _t(state, "restitution")}


def route_apres_detection(state: EtatEVA):
    return "anomalie" if state["alerte"] else "normal"


def build_graph():
    g = StateGraph(EtatEVA)
    g.add_node("detection", node_detection)
    g.add_node("interpretation", node_interpretation)
    g.add_node("correlation", node_correlation)
    g.add_node("confirmation", node_confirmation)
    g.add_node("restitution", node_restitution)
    g.add_edge(START, "detection")
    g.add_conditional_edges("detection", route_apres_detection, {"anomalie": "interpretation", "normal": END})
    g.add_edge("interpretation", "correlation")
    g.add_edge("correlation", "confirmation")
    g.add_edge("confirmation", "restitution")
    g.add_edge("restitution", END)
    return g.compile()


_graph = None


def process(window: dict, history: list, baseline: dict, config: Optional[dict] = None) -> dict[str, Any]:
    """Fait passer UNE fenêtre dans les 5 agents. Renvoie l'état final."""
    global _graph
    if _graph is None:
        _graph = build_graph()
    state = _graph.invoke({"window": window, "history": history, "baseline": baseline,
                           "config": config or {}, "timings": {"debut": time.time()}})
    return state
