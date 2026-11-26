"""
Eclipse attack (labo uniquement) — la victime ne voit plus que des attaquants.

Les 4 étapes :
  1. Préparer   : démarrer N nœuds Sybil sur attack_net. Ils sont coupés de la chaîne
                  honnête, donc bloqués sur un vieux bloc.
  2. Les places : chaque attaquant se connecte à la victime (admin.addPeer)
                  et prend une place parmi ses 10 slots (maxpeers = 10).
  3. Couper     : on débranche la victime du réseau honnête (docker network disconnect).
                  Les attaquants restent : ils prennent les places libérées.
  4. Résultat   : la victime ne parle qu'aux attaquants -> plus de nouveaux blocs,
                  le retard de synchronisation monte.

Arrêt (stop) : on rebranche la victime au réseau honnête et on supprime les attaquants.

Usage direct (sans le lanceur d'expériences) :
    python attacks/eclipse/eclipse.py start --attackers 10
    python attacks/eclipse/eclipse.py stop
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lab  # noqa: E402

MAX_ATTACKERS = 10


def attacker_names(n):
    return [f"attacker{i}" for i in range(1, n + 1)]


def start(attackers: int = 10, delay: float = 1.0, **_):
    names = attacker_names(min(attackers, MAX_ATTACKERS))
    print(f"[eclipse] 1/4 démarrage de {len(names)} nœuds Sybil")
    lab.compose("up", "-d", *names)
    for name in names:
        lab.wait_geth(f"eva-{name}")

    print("[eclipse] 2/4 les attaquants prennent les places de la victime")
    enode = lab.victim_enode()
    for name in names:
        lab.geth(f"eva-{name}", f'admin.addPeer("{enode}")')  # pair « static » : il revient toujours
        time.sleep(delay)
    time.sleep(5)

    print("[eclipse] 3/4 on coupe la victime du réseau honnête")
    lab.cut_victim_from_honest()
    print("[eclipse] 4/4 victime isolée : elle ne parle qu'aux attaquants")


def stop(attackers: int = MAX_ATTACKERS, **_):
    print("[eclipse] arrêt : victime rebranchée au réseau honnête, attaquants supprimés")
    lab.reconnect_victim_to_honest()
    lab.compose("rm", "-sf", *attacker_names(MAX_ATTACKERS), check=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Eclipse attack (labo EVA-Guard uniquement)")
    parser.add_argument("action", choices=["start", "stop"])
    parser.add_argument("--attackers", type=int, default=10)
    parser.add_argument("--delay", type=float, default=1.0, help="secondes entre deux attaquants")
    args = parser.parse_args()
    start(args.attackers, args.delay) if args.action == "start" else stop()
