"""
Petits outils communs pour piloter le labo (Docker, console Geth, contexte des expériences).

⚠ Règle d'or : ces scripts agissent SEULEMENT sur les conteneurs du labo EVA-Guard.
"""

import json
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILE = ROOT / "infra" / "docker-compose.yml"
CONFIG = ROOT / "infra" / "config"
RAW_DIR = ROOT / "data" / "raw"
CONTEXT_FILE = RAW_DIR / "context.json"
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"

HONEST_NET = "eva_honest_net"
VICTIM = "eva-victim"
VICTIM_HONEST_IP = "172.28.0.100"
VICTIM_ATTACK_IP = "172.29.0.100"


def run(*cmd, check=True, quiet=True):
    """Lance une commande et renvoie sa sortie texte."""
    result = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and result.returncode != 0:
        raise RuntimeError(f"{' '.join(map(str, cmd))}\n{result.stderr.strip()}")
    if not quiet:
        print(result.stdout.strip())
    return result.stdout.strip()


def compose(*args, check=True):
    return run("docker", "compose", "-f", COMPOSE_FILE, "--profile", "attack", *args, check=check)


def geth(container: str, js: str, check=True) -> str:
    """Exécute du JavaScript dans la console Geth d'un conteneur (ex. "admin.peers.length")."""
    return run("docker", "exec", container, "geth", "attach", "--exec", js, "/data/geth.ipc", check=check)


def wait_geth(container: str, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if geth(container, "eth.blockNumber", check=False).isdigit():
            return
        time.sleep(1)
    raise TimeoutError(f"{container} ne répond pas")


def nodes() -> dict:
    return json.loads((CONFIG / "nodes.json").read_text(encoding="utf-8"))


def victim_enode(ip=VICTIM_ATTACK_IP) -> str:
    return f"enode://{nodes()['victim']['enode_id']}@{ip}:30303"


def victim_in_honest_net() -> bool:
    nets = run("docker", "inspect", VICTIM, "--format", "{{json .NetworkSettings.Networks}}")
    return HONEST_NET in json.loads(nets)


def cut_victim_from_honest():
    if victim_in_honest_net():
        run("docker", "network", "disconnect", HONEST_NET, VICTIM)


def reconnect_victim_to_honest():
    if not victim_in_honest_net():
        run("docker", "network", "connect", "--ip", VICTIM_HONEST_IP, HONEST_NET, VICTIM)


def _rpc(url, method, params=None):
    import requests

    r = requests.post(url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []}, timeout=5)
    return r.json()["result"]


def victim_health():
    """(nombre de pairs honnêtes connus, retard de sync) de la victime."""
    honest = {n["enode_id"] for n in nodes().values() if n["role"] == "honest"}
    peers = _rpc("http://127.0.0.1:18545", "admin_peers")
    n_honest = sum(1 for p in peers if p["enode"].split("enode://")[1].split("@")[0] in honest)
    lag = int(_rpc("http://127.0.0.1:8546", "eth_blockNumber"), 16) - int(_rpc("http://127.0.0.1:18545", "eth_blockNumber"), 16)
    return n_honest, lag


LAB_NODES = ("eva-signer", "eva-reference", "eva-honest1", "eva-honest2", "eva-honest3", VICTIM)


def ensure_lab_running():
    """Redémarre les nœuds du labo qui sont arrêtés (ex. une maintenance interrompue par Ctrl+C)."""
    for c in LAB_NODES:
        if run("docker", "inspect", "-f", "{{.State.Running}}", c, check=False) != "true":
            print(f"[labo] {c} était arrêté : on le redémarre")
            run("docker", "start", c)
            wait_geth(c)


def remove_attackers():
    """Supprime les attaquants oubliés (ex. une attaque arrêtée par Ctrl+C : ils restaient connectés à la victime)."""
    names = [n for n in run("docker", "ps", "-a", "--filter", "name=eva-attacker", "--format", "{{.Names}}").splitlines()
             if n.startswith("eva-attacker")]
    if names:
        print(f"[labo] {len(names)} attaquants oubliés : on les supprime")
        run("docker", "rm", "-f", *names, check=False)


def wait_healthy(timeout=240):
    """Remise en état du labo : la victime doit avoir >= 3 pairs honnêtes et un retard <= 1 bloc."""
    print("[labo] vérification : la victime est-elle saine ? (jusqu'à 4 min)", flush=True)
    ensure_lab_running()
    remove_attackers()
    reconnect_victim_to_honest()
    t0, helped = time.time(), False
    while time.time() - t0 < timeout:
        try:
            n_honest, lag = victim_health()
            if n_honest >= 3 and lag <= 1:
                return True
        except Exception:
            pass
        if not helped and time.time() - t0 > 30:
            # la découverte est lente : on rappelle à la victime où sont les nœuds honnêtes
            for n in nodes().values():
                if n["role"] == "honest":
                    geth(VICTIM, f'admin.addPeer("{n["enode"]}")', check=False)
            helped = True
        time.sleep(5)
    print(f"[labo] ATTENTION : la victime n'est pas revenue à la normale après {timeout} s")
    return False


def reset_victim():
    """Redémarre la victime (vide sa txpool) puis attend qu'elle soit saine."""
    run("docker", "restart", VICTIM)
    wait_geth(VICTIM)
    wait_healthy()


def set_context(**ctx):
    """Écrit le contexte lu par le collecteur (run_id, scenario, intensity, phase)."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    CONTEXT_FILE.write_text(json.dumps(ctx), encoding="utf-8")


def clear_context():
    CONTEXT_FILE.unlink(missing_ok=True)
