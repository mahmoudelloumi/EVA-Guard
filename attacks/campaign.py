"""
Grande CAMPAGNE d'expériences (une nuit) — autonome.

Ce script :
  1. lance lui-même la collecte (proxy RPC + collecteur) et le trafic normal s'ils ne tournent pas ;
  2. enchaîne tous les runs dans un ordre aléatoire (graine fixe = reproductible) ;
  3. survit aux erreurs : un run raté est noté, le labo est remis en état, et on continue ;
  4. écrit un journal dans data/campagne_<date>.log.

Plan par défaut (66 runs, ~7 min chacun, ~7 h 30) :
  attaques : eclipse (4, 6, 10 attaquants) x4 · dos_tx (faible, moyenne, forte) x3 · dos_conn (idem) x3
  bénins   : restart_peers, restart_victim, tx_burst, cpu, indexer : x6 chacun
  normal   : x6

Usage :
    python attacks/campaign.py --dry-run          # affiche le plan et la durée, sans rien lancer
    python attacks/campaign.py                    # lance la campagne (Ctrl+C pour arrêter proprement)
    python attacks/campaign.py --scale 0.5        # moitié moins de runs
"""

import argparse
import random
import subprocess
import sys
import time
import traceback
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lab  # noqa: E402
import run_scenario  # noqa: E402

BASE_PLAN = (
    [("eclipse", {"attackers": n}) for n in (4, 6, 10)] * 4
    + [(v, {"intensity": i}) for v in ("dos_tx", "dos_conn") for i in ("faible", "moyenne", "forte")] * 3
    + [(f"benign_{b}", {}) for b in ("restart_peers", "restart_victim", "tx_burst", "cpu", "indexer")] * 6
    + [("normal", {})] * 6
)

SERVICES = {
    "proxy RPC": ("http://127.0.0.1:8545/__stats", ["collector/rpc_proxy.py"]),
    "collecteur": ("http://127.0.0.1:9101/metrics", ["collector/collector.py"]),
}


class Stack:
    """Les programmes de fond lancés par la campagne (et seulement eux sont arrêtés à la fin)."""

    def __init__(self, log):
        self.procs, self.log = {}, log

    def _spawn(self, name, args):
        out = open(lab.RAW_DIR / f"campagne_{name.replace(' ', '_')}.out", "a", encoding="utf-8")
        self.procs[name] = subprocess.Popen([str(lab.PYTHON), "-u", *args], cwd=lab.ROOT, stdout=out, stderr=subprocess.STDOUT)
        self.log(f"démarré : {name}")

    def ensure(self):
        for name, (url, args) in SERVICES.items():
            try:
                requests.get(url, timeout=3)
            except requests.RequestException:
                self._spawn(name, args)
                time.sleep(8)
        traffic = self.procs.get("trafic")
        if traffic is None or traffic.poll() is not None:
            self._spawn("trafic", ["traffic/generator.py"])

    def stop(self):
        for name, p in self.procs.items():
            p.terminate()
            self.log(f"arrêté : {name}")


def main():
    parser = argparse.ArgumentParser(description="Campagne d'expériences EVA-Guard (labo uniquement)")
    parser.add_argument("--scale", type=float, default=1.0, help="multiplie le nombre de runs (ex. 0.5)")
    parser.add_argument("--pre", type=float, default=90)
    parser.add_argument("--active", type=float, default=150)
    parser.add_argument("--post", type=float, default=120)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--start", type=int, default=1, help="reprendre au run n° N (même ordre grâce à --seed)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    plan = BASE_PLAN[:]
    rng.shuffle(plan)
    plan = plan[: max(1, round(len(plan) * args.scale))]
    numbered = list(enumerate(plan, 1))[args.start - 1:]  # (numéro dans la campagne, run)
    per_run = args.pre + args.active + args.post + 45  # + remise en état et pause
    total = timedelta(seconds=per_run * len(numbered))
    print(f"Campagne : runs {args.start} à {len(plan)} ({len(numbered)} runs), ~{per_run / 60:.1f} min par run, "
          f"durée ~{total} (fin vers {(datetime.now() + total):%H:%M})")
    if args.dry_run:
        for i, (s, opts) in numbered:
            print(f"  {i:2d}. {s} {opts or ''}")
        return

    log_file = lab.ROOT / "data" / f"campagne_{datetime.now():%Y%m%d_%H%M}.log"

    def log(msg):
        line = f"{datetime.now():%H:%M:%S} {msg}"
        print(line, flush=True)
        with log_file.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    stack = Stack(log)
    ok = failed = 0
    try:
        stack.ensure()
        time.sleep(30)  # quelques fenêtres normales avant de commencer
        for i, (scenario, opts) in numbered:
            stack.ensure()  # relance la collecte ou le trafic s'ils sont tombés
            run_args = SimpleNamespace(scenario=scenario, pre=args.pre, active=args.active, post=args.post,
                                       attackers=opts.get("attackers", 10), intensity=opts.get("intensity", ""))
            log(f"[{i}/{len(plan)}] {scenario} {opts or ''}")
            try:
                run_scenario.one_run(run_args)
                ok += 1
            except KeyboardInterrupt:
                raise
            except Exception:
                failed += 1
                log(f"ÉCHEC du run {scenario} :\n{traceback.format_exc()}")
                try:  # on remet le labo en état et on continue
                    for stop in (run_scenario.SCENARIOS[scenario][1],):
                        if stop:
                            stop(attackers=10)
                    lab.wait_healthy()
                except Exception:
                    log("remise en état impossible, on continue quand même")
                lab.clear_context()
            time.sleep(rng.uniform(10, 25))
    except KeyboardInterrupt:
        log("arrêt demandé (Ctrl+C)")
    finally:
        lab.clear_context()
        stack.stop()
        log(f"FIN : {ok} runs réussis, {failed} échecs. Étape suivante : python evaluation/run_experiments.py")


if __name__ == "__main__":
    main()
