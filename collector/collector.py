"""
Collecteur multi-source d'EVA-Guard.

Toutes les 10 secondes (une « fenêtre »), il mesure la victime dans 4 sources :
  - P2P     : pairs (nombre, diversité, % de pairs honnêtes connus, churn), trafic P2P
  - CHAÎNE  : hauteur victime vs référence, retard de sync, temps depuis le dernier bloc
  - SYSTÈME : CPU, RAM, réseau du conteneur (docker stats)
  - RPC     : requêtes/s, latence, erreurs, méthodes lourdes (lu sur le proxy RPC)

Chaque fenêtre = 1 ligne dans data/raw/collect_<date>.csv.
Les mêmes valeurs sont publiées pour Prometheus/Grafana sur http://127.0.0.1:9101/metrics.

Le contexte de l'expérience en cours (run_id, scénario, phase) est lu dans
data/raw/context.json, écrit par les scripts d'expérience. Sans ce fichier : « normal ».

Usage : python collector/collector.py
"""

import csv
import ipaddress
import json
import math
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import docker
import requests
from prometheus_client import Gauge, start_http_server

ROOT = Path(__file__).resolve().parents[1]
NODES_FILE = ROOT / "infra" / "config" / "nodes.json"
RAW_DIR = ROOT / "data" / "raw"
CONTEXT_FILE = RAW_DIR / "context.json"

VICTIM_RPC = "http://127.0.0.1:18545"  # accès direct (ne passe pas par le proxy)
REFERENCE_RPC = "http://127.0.0.1:8546"
VICTIM_METRICS = "http://127.0.0.1:6060/debug/metrics/prometheus"
PROXY_STATS = "http://127.0.0.1:8545/__stats"
VICTIM_CONTAINER = "eva-victim"
WINDOW_S = 10
EXPORTER_PORT = 9101

ATTACK_SCENARIOS = {"eclipse": "eclipse", "dos_tx": "dos_p2p", "dos_conn": "dos_p2p", "rpc_flood": "rpc_flood"}

# Colonnes du dataset (l'ordre du CSV)
CONTEXT_COLS = ["timestamp", "ts", "run_id", "scenario", "intensity", "phase", "label", "is_attack"]
FEATURES = {
    # P2P
    "peers": "P2P", "peers_inbound": "P2P", "peer_subnets": "P2P", "known_honest_ratio": "P2P",
    "unknown_peers": "P2P", "peers_added": "P2P", "peers_removed": "P2P",
    "p2p_dials_rate": "P2P", "p2p_serves_rate": "P2P", "p2p_ingress_bps": "P2P", "p2p_egress_bps": "P2P",
    "txpool_pending": "P2P", "txpool_queued": "P2P",
    # CHAÎNE
    "height_victim": "CHAIN", "height_ref": "CHAIN", "sync_lag": "CHAIN",
    "secs_since_block": "CHAIN", "block_import_ms": "CHAIN",
    # SYSTÈME
    "cpu_pct": "SYS", "mem_mb": "SYS", "net_rx_bps": "SYS", "net_tx_bps": "SYS",
    # RPC
    "rpc_rps": "RPC", "rpc_p50_ms": "RPC", "rpc_p95_ms": "RPC", "rpc_error_rate": "RPC", "rpc_heavy_ratio": "RPC",
    # santé
    "victim_up": "CHAIN",
}

NaN = float("nan")
session = requests.Session()


# --- Petits outils ------------------------------------------------------------


def rpc(url, method, params=None, timeout=3):
    r = session.post(url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []}, timeout=timeout)
    data = r.json()
    if "error" in data:
        raise RuntimeError(data["error"])
    return data["result"]


_METRIC_LINE = re.compile(r"^([a-zA-Z_:][\w:]*)\s*(\{[^}]*\})?\s+(\S+)$")


def read_geth_metrics():
    """Lit les métriques Prometheus de Geth -> {"nom" ou "nom{labels}": valeur}."""
    text = session.get(VICTIM_METRICS, timeout=3).text
    values = {}
    for line in text.splitlines():
        m = _METRIC_LINE.match(line.strip())
        if m:
            name, labels, value = m.groups()
            values[name + (labels or "")] = float(value)
    return values


def subnet24(remote_address: str) -> str:
    host = remote_address.rsplit(":", 1)[0].strip("[]")
    try:
        return str(ipaddress.ip_network(f"{host}/24", strict=False))
    except ValueError:
        return host


def enode_pubkey(enode_url: str) -> str:
    return enode_url.split("enode://")[1].split("@")[0]


def read_context():
    default = {"run_id": "libre", "scenario": "normal", "intensity": "", "phase": "none"}
    try:
        return {**default, **json.loads(CONTEXT_FILE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return default


# --- Le collecteur ------------------------------------------------------------


class Collector:
    def __init__(self):
        nodes = json.loads(NODES_FILE.read_text(encoding="utf-8"))
        # Les pairs honnêtes « connus » : ce que l'opérateur du nœud sait de son réseau
        self.known_honest = {n["enode_id"] for n in nodes.values() if n["role"] == "honest"}
        self.docker = docker.from_env()
        self.prev_counters = None
        self.prev_peers = None
        self.prev_net = None
        self.prev_time = None
        self.last_height = None
        self.last_height_change = time.time()

    # ---- sources ----

    def collect_p2p_chain(self, row, dt):
        metrics = read_geth_metrics()
        counters = {k: metrics.get(k, 0.0) for k in ("p2p_ingress", "p2p_egress", "p2p_dials", "p2p_serves")}
        if self.prev_counters and dt:
            row["p2p_ingress_bps"] = max(0.0, counters["p2p_ingress"] - self.prev_counters["p2p_ingress"]) / dt
            row["p2p_egress_bps"] = max(0.0, counters["p2p_egress"] - self.prev_counters["p2p_egress"]) / dt
            row["p2p_dials_rate"] = max(0.0, counters["p2p_dials"] - self.prev_counters["p2p_dials"]) / dt
            row["p2p_serves_rate"] = max(0.0, counters["p2p_serves"] - self.prev_counters["p2p_serves"]) / dt
        self.prev_counters = counters
        row["block_import_ms"] = metrics.get('chain_inserts{quantile="0.5"}', NaN) / 1e6

        peers = rpc(VICTIM_RPC, "admin_peers")
        ids = {enode_pubkey(p["enode"]) for p in peers}
        row["peers"] = len(peers)
        row["peers_inbound"] = sum(1 for p in peers if p.get("network", {}).get("inbound"))
        row["peer_subnets"] = len({subnet24(p["network"]["remoteAddress"]) for p in peers})
        honest = len(ids & self.known_honest)
        row["known_honest_ratio"] = honest / len(ids) if ids else 0.0
        row["unknown_peers"] = len(ids - self.known_honest)
        if self.prev_peers is not None:
            row["peers_added"] = len(ids - self.prev_peers)
            row["peers_removed"] = len(self.prev_peers - ids)
        self.prev_peers = ids

        pool = rpc(VICTIM_RPC, "txpool_status")
        row["txpool_pending"] = int(pool["pending"], 16)
        row["txpool_queued"] = int(pool["queued"], 16)

        height = int(rpc(VICTIM_RPC, "eth_blockNumber"), 16)
        now = time.time()
        if height != self.last_height:
            self.last_height, self.last_height_change = height, now
        row["height_victim"] = height
        row["secs_since_block"] = now - self.last_height_change

    def collect_reference(self, row):
        row["height_ref"] = int(rpc(REFERENCE_RPC, "eth_blockNumber"), 16)
        if not math.isnan(row.get("height_victim", NaN)):
            row["sync_lag"] = row["height_ref"] - row["height_victim"]

    def collect_system(self, row, dt):
        s = self.docker.containers.get(VICTIM_CONTAINER).stats(stream=False)
        cpu_delta = s["cpu_stats"]["cpu_usage"]["total_usage"] - s["precpu_stats"]["cpu_usage"]["total_usage"]
        sys_delta = s["cpu_stats"].get("system_cpu_usage", 0) - s["precpu_stats"].get("system_cpu_usage", 0)
        n_cpus = s["cpu_stats"].get("online_cpus") or 1
        row["cpu_pct"] = (cpu_delta / sys_delta) * n_cpus * 100 if sys_delta > 0 else 0.0
        mem = s["memory_stats"]
        row["mem_mb"] = (mem.get("usage", 0) - mem.get("stats", {}).get("inactive_file", 0)) / 2**20
        nets = s.get("networks", {})
        net = (sum(n["rx_bytes"] for n in nets.values()), sum(n["tx_bytes"] for n in nets.values()))
        if self.prev_net and dt:
            row["net_rx_bps"] = max(0, net[0] - self.prev_net[0]) / dt
            row["net_tx_bps"] = max(0, net[1] - self.prev_net[1]) / dt
        self.prev_net = net

    def collect_rpc(self, row):
        s = session.get(PROXY_STATS, timeout=3).json()
        row["rpc_rps"] = s["rps"]
        row["rpc_p50_ms"] = s["p50_ms"]
        row["rpc_p95_ms"] = s["p95_ms"]
        row["rpc_error_rate"] = s["error_rate"]
        row["rpc_heavy_ratio"] = s["heavy_ratio"]

    # ---- une fenêtre ----

    def collect_window(self):
        now = time.time()
        dt = now - self.prev_time if self.prev_time else None
        self.prev_time = now
        row = {name: NaN for name in FEATURES}
        errors = []
        for name, step in (
            ("p2p+chaîne", lambda: self.collect_p2p_chain(row, dt)),
            ("référence", lambda: self.collect_reference(row)),
            ("système", lambda: self.collect_system(row, dt)),
            ("rpc", lambda: self.collect_rpc(row)),
        ):
            try:
                step()
            except Exception as e:  # une source en panne ne doit pas arrêter la collecte
                errors.append(f"{name}: {type(e).__name__}")
        row["victim_up"] = 0.0 if math.isnan(row["height_victim"]) else 1.0
        if row["victim_up"] == 0.0:
            # victime injoignable : on le note, et on fait avancer le temps sans bloc
            row["secs_since_block"] = now - self.last_height_change

        ctx = read_context()
        attack_class = ATTACK_SCENARIOS.get(ctx["scenario"])
        is_attack = attack_class is not None and ctx["phase"] == "active"
        row.update(
            timestamp=datetime.fromtimestamp(now, timezone.utc).isoformat(timespec="seconds"),
            ts=round(now, 3),
            run_id=ctx["run_id"],
            scenario=ctx["scenario"],
            intensity=ctx["intensity"],
            phase=ctx["phase"],
            label=attack_class if is_attack else "normal",
            is_attack=int(is_attack),
        )
        return row, errors


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out_file = RAW_DIR / f"collect_{datetime.now():%Y%m%d_%H%M%S}.csv"
    columns = CONTEXT_COLS + list(FEATURES)

    gauges = {name: Gauge(f"eva_{name}", f"EVA-Guard : {name} (source {src})") for name, src in FEATURES.items()}
    start_http_server(EXPORTER_PORT, addr="127.0.0.1")

    collector = Collector()
    print(f"Collecte toutes les {WINDOW_S} s -> {out_file.relative_to(ROOT)}   (Prometheus : :{EXPORTER_PORT}/metrics)")
    collector.collect_window()  # 1re mesure : sert seulement de point de départ pour les compteurs

    with out_file.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        next_t = math.ceil(time.time() / WINDOW_S) * WINDOW_S
        while True:
            time.sleep(max(0.0, next_t - time.time()))
            row, errors = collector.collect_window()
            writer.writerow({k: (round(v, 4) if isinstance(v, float) and not math.isnan(v) else ("" if isinstance(v, float) else v)) for k, v in row.items()})
            f.flush()
            for name in FEATURES:
                if not math.isnan(row[name]):
                    gauges[name].set(row[name])
            print(
                f"{row['timestamp'][11:19]} [{row['scenario']}/{row['phase']}] pairs={row['peers']:.0f} "
                f"honnêtes={row['known_honest_ratio']:.0%} retard={row['sync_lag']} cpu={row['cpu_pct']:.1f}% "
                f"rpc={row['rpc_rps']}/s" + (f"  (indisponible : {', '.join(errors)})" if errors else ""),
                flush=True,
            )
            next_t += WINDOW_S
            while next_t < time.time():  # si on a pris du retard, on saute des fenêtres
                next_t += WINDOW_S


if __name__ == "__main__":
    main()
