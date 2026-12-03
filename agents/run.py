"""
Fait tourner EVA-Guard (les 5 agents) en LIVE ou en REPLAY.

LIVE   : suit le fichier CSV du collecteur. Chaque nouvelle fenêtre passe dans les agents.
         Le résultat est ajouté à data/decisions.jsonl (lu par le dashboard).
    python agents/run.py

REPLAY : rejoue des fenêtres déjà enregistrées (rapide : pas besoin d'attendre),
         puis affiche le résultat par épisode (run) pour B1, B2 et EVA-Guard.
    python agents/run.py --replay
    python agents/run.py --replay data/raw/collect_20261126_190422.csv
"""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DECISIONS_FILE, RAW_DIR, ROOT, load_baseline  # noqa: E402
import interpretation  # noqa: E402
from graph import process  # noqa: E402

HISTORY = 6  # nombre de fenêtres gardées pour la persistance
INCIDENT_WINDOWS = 6  # une alerte ML ouvre un incident pendant 6 fenêtres (1 min)


def new_incident():
    return {"alerte": None, "left": 0}


def step(row, history, baseline, config, incident):
    """Une fenêtre dans les agents, avec le suivi d'incident (l'enquête continue 1 min après une alerte)."""
    cfg = {**config, "incident_ouvert": incident["alerte"] if incident["left"] > 0 else None}
    state = process(row, history, baseline, cfg)
    if state.get("b1"):
        incident["alerte"], incident["left"] = state["alerte"], INCIDENT_WINDOWS
    else:
        incident["left"] -= 1
    return state


def clean(value):
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    return value


def to_record(state: dict) -> dict:
    w = state["window"]
    dec = state.get("decision") or {}
    return clean({
        "timestamp": w.get("timestamp"), "ts": w.get("ts"), "run_id": w.get("run_id"), "scenario": w.get("scenario"),
        "phase": w.get("phase"), "label": w.get("label"),
        "b1": bool(state.get("b1")), "b2": bool(state.get("b2")),
        "eva": dec.get("decision") == "CONFIRMÉE",
        "decision": dec.get("decision", "normal"),
        "alerte": state.get("alerte"), "hypothese": state.get("hypothese"),
        "preuves": state.get("preuves", []), "confirmation": dec, "rapport": state.get("rapport"),
        "timings": state.get("timings"),
        "mesures": {k: w.get(k) for k in ("peers", "known_honest_ratio", "unknown_peers", "sync_lag", "secs_since_block",
                                           "p2p_ingress_bps", "txpool_pending", "cpu_pct", "rpc_rps", "rpc_p95_ms")},
    })


def short(rec):
    hyp = rec["hypothese"] or {}
    return (f"{(rec['timestamp'] or '')[11:19]} [{rec['scenario']}/{rec['phase']}] "
            f"B1={'ALERTE' if rec['b1'] else '-':6} B2={'ATTAQUE' if rec['b2'] else '-':7} "
            f"EVA={rec['decision']:14} hyp={hyp.get('hypothese', '-')}"
            + (f" [{'LLM' if str(hyp.get('mode')).startswith('llm') else 'règles'}]" if hyp else "")
            + (f" ({rec['confirmation'].get('preuves_vraies')}/{rec['confirmation'].get('preuves_total')} preuves)" if rec["confirmation"] else ""))


def rows_of(df):
    return [r for r in df.to_dict("records")]


# ------------------------------------------------------------------ LIVE


def live(config):
    interpretation.ARRIERE_PLAN = True  # le LLM ne bloque plus la file (les règles répondent en attendant)
    baseline = load_baseline()
    print(f"EVA-Guard en direct (baseline : {baseline['n_windows']} fenêtres normales) -> {DECISIONS_FILE.relative_to(ROOT)}")
    current_file, done, history, incident = None, 0, [], new_incident()
    while True:
        files = sorted(RAW_DIR.glob("collect_*.csv"), key=lambda f: f.stat().st_mtime)
        if not files:
            time.sleep(2)
            continue
        try:
            df = pd.read_csv(files[-1])
        except (pd.errors.EmptyDataError, OSError):
            time.sleep(2)
            continue
        if files[-1] != current_file:
            # Nouveau fichier : on ne retraite pas le passé, on garde juste les dernières fenêtres
            # comme historique (pour la règle de persistance)
            current_file, done = files[-1], max(0, len(df) - 1)
            history = rows_of(df.iloc[max(0, done - HISTORY):done])
        for row in rows_of(df.iloc[done:]):
            history = (history + [row])[-HISTORY:]
            rec = to_record(step(row, history, baseline, config, incident))
            with DECISIONS_FILE.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(short(rec), flush=True)
        done = len(df)
        time.sleep(2)


# ------------------------------------------------------------------ REPLAY


def replay(files, config, out_file=None, quiet=False):
    baseline = load_baseline()
    records = []
    for f in files:
        history, incident = [], new_incident()
        for row in rows_of(pd.read_csv(f)):
            history = (history + [row])[-HISTORY:]
            records.append(to_record(step(row, history, baseline, config, incident)))
    if out_file:
        out_file.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records), encoding="utf-8")
    return records


def episodes(records, labels_file=ROOT / "data" / "labels.csv"):
    """Résultat par épisode (run) : une attaque est « détectée » si au moins une fenêtre
    des phases active/post est marquée attaque. TTD = délai depuis le début de la phase active."""
    labels = pd.read_csv(labels_file) if labels_file.exists() else pd.DataFrame()
    excluded_file = ROOT / "data" / "runs_exclus.csv"  # runs écartés, avec la raison (transparence)
    excluded = set(pd.read_csv(excluded_file)["run_id"]) if excluded_file.exists() else set()
    by_run = {}
    for r in records:
        if r["run_id"] in (None, "libre", "preparation") or r["run_id"] in excluded or r["phase"] not in ("active", "post"):
            continue
        by_run.setdefault(r["run_id"], []).append(r)
    out = []
    for run_id, recs in by_run.items():
        lab = labels[labels["run_id"] == run_id]
        t_active = float(lab["t_active"].iloc[0]) if len(lab) else recs[0]["ts"]
        scenario = recs[0]["scenario"]
        line = {"run_id": run_id, "scenario": scenario, "attaque_reelle": not scenario.startswith(("benign", "normal"))}
        for system in ("b1", "b2", "eva"):
            hits = [r["ts"] for r in recs if r[system]]
            line[system] = bool(hits)
            line[f"{system}_delai_s"] = round(min(hits) - t_active, 1) if hits else None
        out.append(line)
    return pd.DataFrame(out)


def main():
    parser = argparse.ArgumentParser(description="EVA-Guard : les 5 agents en live ou en replay")
    parser.add_argument("--replay", nargs="*", help="rejouer des CSV (par défaut : tous les fichiers de data/raw)")
    parser.add_argument("--detector", default="zscore", choices=["auto", "zscore", "iforest"],
                        help="agent Détection : zscore (défaut, moyenne + 3σ), iforest, ou auto (iforest s'il existe)")
    parser.add_argument("--out", default="data/replay_decisions.jsonl", help="replay : fichier de sortie")
    parser.add_argument("--no-rag", action="store_true", help="ablation : LLM sans documents")
    parser.add_argument("--k", type=int, default=3, help="nombre minimum de preuves vraies")
    parser.add_argument("--sources-off", default="", help="ablation : sources ignorées, ex. SYS,RPC")
    parser.add_argument("--no-persistence", action="store_true", help="ablation : 1 seule fenêtre suffit")
    args = parser.parse_args()
    config = {"rag": not args.no_rag, "k": args.k, "persistance": not args.no_persistence, "detector": args.detector,
              "sources_off": tuple(s for s in args.sources_off.split(",") if s)}

    if args.replay is None:
        live(config)
        return
    files = [Path(f) for f in args.replay] or sorted(RAW_DIR.glob("collect_*.csv"))
    records = replay(files, config, out_file=ROOT / args.out)
    for r in records:
        if r["b1"] or r["phase"] in ("active",):
            print(short(r))
    ep = episodes(records)
    if not ep.empty:
        print("\nRésultat par épisode (True = « attaque » décidée) :")
        print(ep.to_string(index=False))


if __name__ == "__main__":
    main()
