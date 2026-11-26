"""
Agent 1 — DÉTECTION.

Entrée  : une fenêtre de 10 s (les features).
Sortie  : une ALERTE (score d'anomalie + features les plus anormales), ou rien.

Méthode : z-score par rapport à la baseline normale.
    z = (valeur - moyenne normale) / écart-type normal
    anomalie si |z| >= SEUIL pour au moins une feature surveillée.

Si un modèle ML entraîné existe (detection/models/iforest.joblib, semaines 9-10),
on l'utilise à la place (Isolation Forest).

⚠ Une alerte n'est PAS une preuve : c'est seulement « quelque chose de bizarre ».
"""

import math

from common import ROOT, num, zscore

SEUIL_Z = 3.0  # « moyenne + 3σ », comme dans le plan
MODEL_FILE = ROOT / "detection" / "models" / "iforest.joblib"

# Features surveillées (les compteurs absolus comme la hauteur de bloc sont exclus)
WATCHED = [
    "peers", "known_honest_ratio", "unknown_peers", "peers_added", "peers_removed",
    "p2p_dials_rate", "p2p_serves_rate", "p2p_ingress_bps", "txpool_pending",
    "sync_lag", "secs_since_block", "block_import_ms",
    "cpu_pct", "mem_mb",
    "rpc_rps", "rpc_p95_ms", "rpc_error_rate", "rpc_heavy_ratio",
]

_model = None


def _ml_model():
    global _model
    if _model is None and MODEL_FILE.exists():
        import joblib

        _model = joblib.load(MODEL_FILE)
    return _model


def detect(window: dict, baseline: dict, detector: str = "auto"):
    """detector : "auto" (Isolation Forest s'il est entraîné, sinon z-score), "zscore" ou "iforest"."""
    z = {name: zscore(num(window, name), name, baseline) for name in WATCHED}
    top = sorted(z.items(), key=lambda kv: abs(kv[1]), reverse=True)[:6]
    score = abs(top[0][1]) if top else 0.0
    if num(window, "victim_up") == 0:  # la victime ne répond plus : toujours bizarre
        score = max(score, SEUIL_Z)

    methode = "z-score"
    is_anomaly = score >= SEUIL_Z
    model = _ml_model() if detector in ("auto", "iforest") else None
    if detector == "iforest" and model is None:
        raise FileNotFoundError("Isolation Forest non entraîné : lance python detection/train.py")
    if model is not None:
        methode = "isolation-forest"
        x = [[0.0 if math.isnan(num(window, f)) else num(window, f) for f in model["features"]]]
        ml_score = -float(model["model"].score_samples(x)[0])  # plus grand = plus anormal
        is_anomaly = ml_score >= model["threshold"]
        score = ml_score

    if not is_anomaly:
        return None
    return {
        "score": round(score, 3),
        "methode": methode,
        "top_features": [
            {"feature": name, "z": round(val, 2), "valeur": num(window, name),
             "normale": round(baseline["features"][name]["mean"], 3)}
            for name, val in top if abs(val) >= 2
        ],
    }
