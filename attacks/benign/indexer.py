"""
Indexeur LÉGITIME (anomalie bénigne) : il lit les logs des derniers blocs en boucle,
à un rythme raisonnable, via le proxy RPC. Ça ressemble un peu à un RPC flood,
mais ce n'est pas une attaque.
"""

import random
import time

import requests

PROXY_RPC = "http://127.0.0.1:8545"


def rpc(method, params):
    return requests.post(PROXY_RPC, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, timeout=10).json()


while True:
    try:
        head = int(rpc("eth_blockNumber", [])["result"], 16)
        start = max(0, head - random.randint(50, 200))
        rpc("eth_getLogs", [{"fromBlock": hex(start), "toBlock": hex(head)}])
        rpc("eth_getBlockByNumber", [hex(random.randint(start, head)), True])
    except Exception:
        pass
    time.sleep(random.uniform(0.2, 0.5))  # 2 à 5 lectures lourdes par seconde
