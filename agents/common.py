"""
Outils communs aux agents : chemins, features, baseline normale, lecture des données.

La BASELINE = le comportement normal de la victime : pour chaque feature,
la valeur « normale » (médiane) et la dispersion normale (MAD x 1,4826, équivalent robuste
de l'écart-type) mesurées pendant les fenêtres normales.
(Les clés s'appellent "mean" et "std" pour rester simples.)
Les agents comparent chaque nouvelle fenêtre à cette baseline.

Calculer la baseline (après avoir collecté du trafic normal) :
    python agents/common.py
"""

import json
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from collector.collector import FEATURES  # noqa: E402  (nom de la feature -> source P2P/CHAIN/SYS/RPC)

RAW_DIR = ROOT / "data" / "raw"
BASELINE_FILE = ROOT / "agents" / "baseline.json"
DECISIONS_FILE = ROOT / "data" / "decisions.jsonl"

# Écart-type minimum par feature : évite qu'une toute petite variation donne un z-score énorme
STD_FLOOR = {
    "peers": 1, "peers_inbound": 1, "peer_subnets": 1, "known_honest_ratio": 0.1, "unknown_peers": 1,
    "peers_added": 1, "peers_removed": 1, "p2p_dials_rate": 0.2, "p2p_serves_rate": 0.2,
    "p2p_ingress_bps": 300, "p2p_egress_bps": 300, "txpool_pending": 5, "txpool_queued": 5,
    "height_victim": 1, "height_ref": 1, "sync_lag": 1, "secs_since_block": 3, "block_import_ms": 5,
    "cpu_pct": 2, "mem_mb": 20, "net_rx_bps": 2000, "net_tx_bps": 5000,
    "rpc_rps": 1, "rpc_p50_ms": 2, "rpc_p95_ms": 3, "rpc_error_rate": 0.02, "rpc_heavy_ratio": 0.1,
    "victim_up": 0.1,
}


def is_normal_window(df: pd.DataFrame) -> pd.Series:
    """Fenêtres « normales » : hors expérience, ou phase pre d'une expérience."""
    return (df["scenario"].eq("normal") & df["phase"].isin(["none", "pre", "active", "post"])) | df["phase"].eq("pre")


def load_raw(files=None) -> pd.DataFrame:
    files = files or sorted(RAW_DIR.glob("collect_*.csv"))
    frames = [pd.read_csv(f) for f in files if f.stat().st_size > 0]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def compute_baseline(df: pd.DataFrame) -> dict:
    # fenêtres normales ET labo en bonne santé (sinon un incident du labo fausserait la référence)
    healthy = df["victim_up"].eq(1) & df["peers"].ge(3) & df["sync_lag"].le(2)
    normal = df[is_normal_window(df) & healthy]
    baseline = {"n_windows": int(len(normal)), "features": {}}
    for name in FEATURES:
        col = pd.to_numeric(normal[name], errors="coerce").dropna()
        # Statistiques ROBUSTES : médiane et MAD (écart absolu médian). Quelques fenêtres
        # bizarres restées dans le « normal » ne peuvent pas fausser la référence.
        mean = float(col.median()) if len(col) else 0.0
        std = float(1.4826 * (col - mean).abs().median()) if len(col) > 1 else 0.0
        baseline["features"][name] = {"mean": mean, "std": std, "std_eff": max(std, STD_FLOOR.get(name, 1e-6))}
    return baseline


def load_baseline() -> dict:
    return json.loads(BASELINE_FILE.read_text(encoding="utf-8"))


def zscore(value, name, baseline) -> float:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return 0.0
    b = baseline["features"][name]
    return (float(value) - b["mean"]) / b["std_eff"]


def num(row, name):
    """Valeur numérique d'une feature (NaN si absente)."""
    try:
        v = float(row.get(name))
        return v
    except (TypeError, ValueError):
        return float("nan")


if __name__ == "__main__":
    df = load_raw()
    if df.empty:
        sys.exit("Aucune donnée dans data/raw/. Lance d'abord la collecte.")
    b = compute_baseline(df)
    BASELINE_FILE.write_text(json.dumps(b, indent=2), encoding="utf-8")
    print(f"Baseline calculée sur {b['n_windows']} fenêtres normales -> {BASELINE_FILE.relative_to(ROOT)}")
    for name in ("peers", "known_honest_ratio", "sync_lag", "cpu_pct", "p2p_ingress_bps", "txpool_pending", "rpc_rps", "rpc_p95_ms"):
        f = b["features"][name]
        print(f"  {name:<20} moyenne={f['mean']:10.3f}  écart-type={f['std']:9.3f}")
