"""
Lanceur d'expériences EVA-Guard.

Un « run » = 3 phases :
    pre     (normal)          ex. 2 min
    active  (attaque/anomalie) ex. 3 min
    post    (récupération)    ex. 2 min

Pendant le run, il écrit data/raw/context.json : le collecteur ajoute ces infos à
chaque ligne du dataset (run_id, scenario, phase, label). À la fin, il ajoute une
ligne dans data/labels.csv.

À lancer PENDANT que tournent : rpc_proxy.py, collector.py et traffic/generator.py.

Exemples :
    python attacks/run_scenario.py eclipse
    python attacks/run_scenario.py eclipse --attackers 6 --repeat 3
    python attacks/run_scenario.py benign_restart_peers --pre 60 --active 120 --post 120
    python attacks/run_scenario.py --list
"""

import argparse
import csv
import random
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "eclipse"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "benign"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "dos_p2p"))
import benign  # noqa: E402
import dos  # noqa: E402
import eclipse  # noqa: E402
import lab  # noqa: E402

LABELS_FILE = lab.ROOT / "data" / "labels.csv"
LABEL_COLS = ["run_id", "scenario", "intensity", "n_attackers", "t_pre", "t_active", "t_post", "t_end"]

# nom -> (start, stop). "normal" = un run sans rien (utile pour avoir des épisodes normaux)
SCENARIOS = {
    "normal": (lambda **_: print("[normal] rien à faire"), None),
    "eclipse": (eclipse.start, eclipse.stop),
    **dos.SCENARIOS,
    **benign.SCENARIOS,
}
CLEANUP = {**dos.CLEANUP}


def check_services():
    problems = []
    for name, url in (("proxy RPC", "http://127.0.0.1:8545/__stats"), ("collecteur", "http://127.0.0.1:9101/metrics")):
        try:
            requests.get(url, timeout=3)
        except requests.RequestException:
            problems.append(name)
    if problems:
        sys.exit(f"ERREUR : {', '.join(problems)} ne tourne pas. Lance d'abord collector/rpc_proxy.py et collector/collector.py.")


def wait(seconds, label):
    end = time.time() + seconds
    while (left := end - time.time()) > 0:
        print(f"\r  {label} : encore {left:4.0f} s ", end="", flush=True)
        time.sleep(min(5, left))
    print()


def one_run(args):
    run_id = f"{args.scenario}_{datetime.now():%Y%m%d_%H%M%S}"
    start, stop = SCENARIOS[args.scenario]
    ctx = {"run_id": run_id, "scenario": args.scenario, "intensity": args.intensity or ""}
    times = {}
    print(f"\n=== Run {run_id} ===")
    # Remise en état du labo (ces fenêtres ne comptent ni dans la baseline ni dans l'évaluation)
    lab.set_context(run_id="preparation", scenario="preparation", intensity="", phase="none")
    lab.wait_healthy()
    try:
        times["t_pre"] = time.time()
        lab.set_context(**ctx, phase="pre")
        wait(args.pre, "pre (normal)")

        times["t_active"] = time.time()
        lab.set_context(**ctx, phase="active")
        start(attackers=args.attackers, active=args.active, intensity=args.intensity or "moyenne")
        wait(args.active - (time.time() - times["t_active"]), "active")
    finally:
        if stop:
            stop(attackers=args.attackers)
        times["t_post"] = time.time()
        lab.set_context(**ctx, phase="post")
    wait(args.post, "post (récupération)")
    times["t_end"] = time.time()
    if args.scenario in CLEANUP:
        print("  remise en état du labo...")
        lab.set_context(run_id="preparation", scenario="preparation", intensity="", phase="none")
        CLEANUP[args.scenario]()
    lab.clear_context()

    new_file = not LABELS_FILE.exists()
    with LABELS_FILE.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LABEL_COLS)
        if new_file:
            w.writeheader()
        w.writerow({"run_id": run_id, "scenario": args.scenario, "intensity": args.intensity or "",
                    "n_attackers": args.attackers if args.scenario == "eclipse" else "",
                    **{k: round(v, 1) for k, v in times.items()}})
    print(f"=== Fin du run {run_id} ===")


def main():
    parser = argparse.ArgumentParser(description="Lanceur d'expériences EVA-Guard (labo uniquement)")
    parser.add_argument("scenario", nargs="?", help="nom du scénario (voir --list)")
    parser.add_argument("--list", action="store_true", help="liste des scénarios")
    parser.add_argument("--pre", type=float, default=120)
    parser.add_argument("--active", type=float, default=180)
    parser.add_argument("--post", type=float, default=120)
    parser.add_argument("--attackers", type=int, default=10, help="Eclipse : nombre de nœuds Sybil")
    parser.add_argument("--intensity", default="", help="DoS : faible / moyenne / forte (défaut : moyenne)")
    parser.add_argument("--repeat", type=int, default=1)
    args = parser.parse_args()

    if args.list or not args.scenario:
        print("Scénarios :", ", ".join(SCENARIOS))
        return
    if args.scenario not in SCENARIOS:
        sys.exit(f"Scénario inconnu : {args.scenario}. Disponibles : {', '.join(SCENARIOS)}")
    check_services()
    # Un seul run à la fois : deux attaques en même temps faussent tout
    if lab.CONTEXT_FILE.exists() and time.time() - lab.CONTEXT_FILE.stat().st_mtime < 600:
        sys.exit(f"ERREUR : un autre run tourne déjà ({lab.CONTEXT_FILE.read_text(encoding='utf-8')}).\n"
                 "Attends sa fin (« === Fin du run ... === »). S'il a planté, supprime data\\raw\\context.json.")
    try:
        for i in range(args.repeat):
            one_run(args)
            if i < args.repeat - 1:
                wait(random.uniform(20, 40), "pause entre deux runs")
    except KeyboardInterrupt:
        lab.clear_context()
        print("\nRun arrêté (Ctrl+C). Le labo sera remis en état au début du prochain run.")


if __name__ == "__main__":
    main()
