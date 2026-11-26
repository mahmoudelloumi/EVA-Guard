"""
Proxy RPC devant la victime (source de preuves « RPC »).

Les applications (trafic normal, indexeur, attaque RPC flood) appellent le proxy
sur http://127.0.0.1:8545. Le proxy transmet chaque requête à la victime
(http://127.0.0.1:18545) et note : la méthode, la durée, l'erreur éventuelle.

Toutes les 10 s, le collecteur lit les statistiques sur /__stats
(cette lecture remet les compteurs à zéro).

Usage : python collector/rpc_proxy.py
"""

import asyncio
import json
import time
from collections import Counter

from aiohttp import ClientSession, ClientTimeout, web

LISTEN_HOST = "127.0.0.1"
LISTEN_PORT = 8545
TARGET = "http://127.0.0.1:18545"  # RPC direct de la victime
TIMEOUT_S = 10
HEAVY_METHODS = ("eth_getLogs", "eth_call", "eth_estimateGas", "debug_")  # méthodes coûteuses


def percentile(values, p):
    if not values:
        return 0.0
    values = sorted(values)
    k = min(len(values) - 1, int(round(p / 100 * (len(values) - 1))))
    return values[k]


class Stats:
    """Compteurs de la fenêtre en cours."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.since = time.time()
        self.calls = 0  # nombre d'appels JSON-RPC (un batch de 5 = 5 appels)
        self.errors = 0
        self.latencies_ms = []  # une valeur par requête HTTP
        self.methods = Counter()

    def snapshot_and_reset(self):
        window = max(time.time() - self.since, 1e-6)
        heavy = sum(n for m, n in self.methods.items() if m.startswith(HEAVY_METHODS))
        snap = {
            "window_s": round(window, 2),
            "calls": self.calls,
            "rps": round(self.calls / window, 3),
            "errors": self.errors,
            "error_rate": round(self.errors / self.calls, 4) if self.calls else 0.0,
            "p50_ms": round(percentile(self.latencies_ms, 50), 2),
            "p95_ms": round(percentile(self.latencies_ms, 95), 2),
            "heavy_ratio": round(heavy / self.calls, 4) if self.calls else 0.0,
            "top_method": self.methods.most_common(1)[0][0] if self.methods else "",
            "methods": dict(self.methods),
        }
        self.reset()
        return snap


def count_errors(response_body: bytes) -> int:
    try:
        data = json.loads(response_body)
    except ValueError:
        return 1
    items = data if isinstance(data, list) else [data]
    return sum(1 for item in items if isinstance(item, dict) and "error" in item)


async def handle_rpc(request: web.Request) -> web.Response:
    stats: Stats = request.app["stats"]
    body = await request.read()

    try:
        payload = json.loads(body)
        calls = payload if isinstance(payload, list) else [payload]
        methods = [c.get("method", "?") for c in calls if isinstance(c, dict)]
    except ValueError:
        methods = ["(invalide)"]
    stats.calls += len(methods)
    stats.methods.update(methods)

    start = time.perf_counter()
    try:
        async with request.app["session"].post(
            TARGET, data=body, headers={"Content-Type": "application/json"}
        ) as resp:
            answer = await resp.read()
            status = resp.status
    except (asyncio.TimeoutError, OSError) as e:
        stats.latencies_ms.append((time.perf_counter() - start) * 1000)
        stats.errors += len(methods)
        return web.json_response({"jsonrpc": "2.0", "id": None, "error": {"code": -32000, "message": f"proxy: {e!r}"}}, status=502)

    stats.latencies_ms.append((time.perf_counter() - start) * 1000)
    stats.errors += len(methods) if status != 200 else count_errors(answer)
    return web.Response(body=answer, status=status, content_type="application/json")


async def handle_stats(request: web.Request) -> web.Response:
    return web.json_response(request.app["stats"].snapshot_and_reset())


async def on_startup(app):
    app["session"] = ClientSession(timeout=ClientTimeout(total=TIMEOUT_S))


async def on_cleanup(app):
    await app["session"].close()


def main():
    app = web.Application(client_max_size=10 * 1024 * 1024)
    app["stats"] = Stats()
    app.router.add_post("/", handle_rpc)
    app.router.add_get("/__stats", handle_stats)
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)
    print(f"Proxy RPC : http://{LISTEN_HOST}:{LISTEN_PORT}  ->  {TARGET}   (stats : /__stats)")
    web.run_app(app, host=LISTEN_HOST, port=LISTEN_PORT, print=None, access_log=None)


if __name__ == "__main__":
    main()
