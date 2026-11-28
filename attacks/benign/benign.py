"""
Anomalies BÉNIGNES : des situations normales mais bizarres.

Le ML va sonner. Mais ce ne sont PAS des attaques : EVA-Guard doit répondre
« NON CONFIRMÉE ». C'est comme ça qu'on mesure les faux positifs évités.

| Scénario               | Ce qu'on fait                                 | Ressemble à   |
|------------------------|-----------------------------------------------|---------------|
| benign_restart_peers   | 3 nœuds honnêtes s'arrêtent 30 s (maintenance) | Eclipse       |
| benign_restart_victim  | la victime s'arrête 30 s (maintenance)        | Eclipse       |
| benign_tx_burst        | pic de transactions légitimes (x20)           | DoS P2P       |
| benign_cpu             | une tâche lourde tourne sur la machine        | DoS P2P       |
| benign_indexer         | un indexeur lit beaucoup de logs (RPC)        | RPC flood     |
"""

import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lab  # noqa: E402

_processes = []


def _spawn(*args):
    _processes.append(subprocess.Popen([str(lab.PYTHON), *map(str, args)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))


def _stop_spawned(**_):
    while _processes:
        p = _processes.pop()
        p.terminate()
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()


# --- un start / stop par scénario ---------------------------------------------------


def restart_peers_start(**_):
    print("[bénin] maintenance : 3 pairs honnêtes s'arrêtent 30 s puis redémarrent")
    peers = ("eva-honest1", "eva-honest2", "eva-honest3")
    lab.run("docker", "stop", "-t", "5", *peers)
    try:
        time.sleep(30)
    finally:  # même avec Ctrl+C, on redémarre les pairs
        lab.run("docker", "start", *peers)


def restart_victim_start(**_):
    print("[bénin] maintenance de la victime : arrêt 30 s puis redémarrage")
    lab.run("docker", "stop", "-t", "10", lab.VICTIM)
    try:
        time.sleep(30)
    finally:  # même avec Ctrl+C, on redémarre la victime
        lab.run("docker", "start", lab.VICTIM)


def tx_burst_start(active: float = 180, **_):
    print("[bénin] pic de transactions légitimes (~10 tx/s)")
    _spawn(lab.ROOT / "traffic" / "generator.py", "--tx-rate", 10, "--rpc-rate", 0, "--accounts", "3,4", "--duration", active)


def cpu_start(active: float = 180, **_):
    print("[bénin] tâche lourde sur la machine de la victime (2 cœurs)")
    loop = f"timeout {int(active)} sh -c 'while :; do :; done'"
    lab.run("docker", "exec", "-d", lab.VICTIM, "sh", "-c", f"{loop} & {loop} & wait")


def cpu_stop(**_):
    lab.run("docker", "exec", lab.VICTIM, "sh", "-c", "pkill -f 'while :; do :; done' || true", check=False)


def indexer_start(**_):
    print("[bénin] indexeur légitime : eth_getLogs en boucle, rythme raisonnable")
    _spawn(Path(__file__).resolve().parent / "indexer.py")


SCENARIOS = {
    "benign_restart_peers": (restart_peers_start, None),
    "benign_restart_victim": (restart_victim_start, None),
    "benign_tx_burst": (tx_burst_start, _stop_spawned),
    "benign_cpu": (cpu_start, cpu_stop),
    "benign_indexer": (indexer_start, _stop_spawned),
}
