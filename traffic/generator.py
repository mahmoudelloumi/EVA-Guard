"""
Générateur de trafic NORMAL pour le labo EVA-Guard.

Il simule les utilisateurs normaux du réseau :
  - des transactions (petits transferts d'ETH entre les comptes « traffic ») :
      70 % envoyées à un nœud honnête (elles arrivent à la victime par P2P),
      30 % envoyées directement à la victime via le proxy RPC ;
  - des appels RPC de lecture sur la victime (solde, dernier bloc, logs...).

Le rythme varie tout le temps (vague lente + hasard) pour que la baseline
« normale » ne soit pas trop régulière.

Usage :
    python traffic/generator.py                      # trafic normal, sans fin
    python traffic/generator.py --tx-rate 10 --rpc-rate 0 --accounts 3,4 --duration 120
                                                     # pic de transactions légitimes (anomalie bénigne)
"""

import argparse
import json
import math
import random
import threading
import time
from pathlib import Path

import requests
from eth_account import Account

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "infra" / "config"
PROXY_RPC = "http://127.0.0.1:8545"  # la victime, via le proxy (mesuré)
HONEST_RPC = "http://127.0.0.1:8546"  # le nœud référence (honnête)
CHAIN_ID = 1337
GWEI = 10**9

READ_METHODS = [  # (méthode, poids)
    ("eth_blockNumber", 30),
    ("eth_getBalance", 20),
    ("eth_getBlockByNumber", 15),
    ("eth_gasPrice", 10),
    ("eth_getTransactionCount", 10),
    ("eth_getLogs", 5),
    ("net_peerCount", 5),
    ("eth_chainId", 5),
]

stop = threading.Event()
counters = {"tx": 0, "tx_err": 0, "rpc": 0, "rpc_err": 0}


def rpc(url, method, params=None, timeout=5):
    r = requests.post(url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []}, timeout=timeout)
    data = r.json()
    if "error" in data:
        raise RuntimeError(data["error"].get("message", data["error"]))
    return data["result"]


def load_accounts(indexes):
    """Déchiffre les clés des comptes « traffic » choisis (keystore + mot de passe du labo)."""
    accounts = json.loads((CONFIG / "accounts.json").read_text(encoding="utf-8"))
    password = (CONFIG / "password.txt").read_text(encoding="ascii").strip()
    by_address = {}
    for f in (CONFIG / "keystore").iterdir():
        by_address[json.loads(f.read_text(encoding="utf-8"))["address"].lower()] = f
    result = []
    for i in indexes:
        address = accounts["traffic"][i]
        keyfile = json.loads(by_address[address[2:].lower()].read_text(encoding="utf-8"))
        result.append(Account.from_key(Account.decrypt(keyfile, password)))
    return result


def variable_rate(base, t):
    """Rythme qui change : une vague de 10 min (+/- 60 %) et un peu de hasard."""
    if base <= 0:
        return 0.0
    wave = 1 + 0.6 * math.sin(2 * math.pi * t / 600)
    return max(0.05, base * wave * random.uniform(0.6, 1.4))


def tx_loop(senders, base_rate, t0):
    nonces = {a.address: int(rpc(HONEST_RPC, "eth_getTransactionCount", [a.address, "pending"]), 16) for a in senders}
    others = [a.address for a in senders]
    while not stop.is_set():
        rate = variable_rate(base_rate, time.time() - t0)
        if rate == 0:
            return
        sender = random.choice(senders)
        tx = {
            "type": 2,
            "chainId": CHAIN_ID,
            "nonce": nonces[sender.address],
            "to": random.choice([a for a in others if a != sender.address] or others),
            "value": random.randint(1, 10**15),  # au plus 0,001 ETH
            "gas": 21000,
            "maxFeePerGas": 3 * GWEI,
            "maxPriorityFeePerGas": 1 * GWEI,
        }
        raw = "0x" + sender.sign_transaction(tx).raw_transaction.hex().removeprefix("0x")
        url = HONEST_RPC if random.random() < 0.7 else PROXY_RPC
        try:
            rpc(url, "eth_sendRawTransaction", [raw])
            nonces[sender.address] += 1
            counters["tx"] += 1
        except Exception:
            counters["tx_err"] += 1
            try:  # souvent un problème de nonce : on le relit sur la chaîne
                nonces[sender.address] = int(rpc(HONEST_RPC, "eth_getTransactionCount", [sender.address, "pending"]), 16)
            except Exception:
                pass
        stop.wait(random.expovariate(rate))


def read_loop(addresses, base_rate, t0):
    methods, weights = zip(*READ_METHODS)
    while not stop.is_set():
        rate = variable_rate(base_rate, time.time() - t0 + 137)  # décalé par rapport aux tx
        if rate == 0:
            return
        method = random.choices(methods, weights)[0]
        params = []
        if method in ("eth_getBalance", "eth_getTransactionCount"):
            params = [random.choice(addresses), "latest"]
        elif method == "eth_getBlockByNumber":
            params = ["latest", False]
        elif method == "eth_getLogs":
            params = [{"fromBlock": "latest"}]  # petite plage : un indexeur normal
        try:
            rpc(PROXY_RPC, method, params)
            counters["rpc"] += 1
        except Exception:
            counters["rpc_err"] += 1
        stop.wait(random.expovariate(rate))


def main():
    parser = argparse.ArgumentParser(description="Trafic normal pour le labo EVA-Guard")
    parser.add_argument("--accounts", default="0,1,2", help="index des comptes 'traffic' utilisés (0 à 4)")
    parser.add_argument("--tx-rate", type=float, default=0.5, help="transactions par seconde (moyenne)")
    parser.add_argument("--rpc-rate", type=float, default=3.0, help="appels RPC de lecture par seconde (moyenne)")
    parser.add_argument("--duration", type=float, default=0, help="durée en secondes (0 = sans fin)")
    args = parser.parse_args()

    senders = load_accounts([int(i) for i in args.accounts.split(",")])
    addresses = [a.address for a in senders]
    t0 = time.time()
    threads = [
        threading.Thread(target=tx_loop, args=(senders, args.tx_rate, t0), daemon=True),
        threading.Thread(target=read_loop, args=(addresses, args.rpc_rate, t0), daemon=True),
    ]
    for t in threads:
        t.start()
    print(f"Trafic normal : ~{args.tx_rate} tx/s, ~{args.rpc_rate} lectures RPC/s, comptes {args.accounts}")

    try:
        while not stop.is_set():
            stop.wait(30)
            print(f"  {counters['tx']} tx ({counters['tx_err']} erreurs) · {counters['rpc']} lectures RPC ({counters['rpc_err']} erreurs)", flush=True)
            if args.duration and time.time() - t0 >= args.duration:
                stop.set()
    except KeyboardInterrupt:
        stop.set()
    print("Arrêt du trafic.")


if __name__ == "__main__":
    main()
