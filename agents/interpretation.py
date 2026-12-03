"""
Agent 2 — INTERPRÉTATION (LLM + RAG) : il propose une HYPOTHÈSE.

Entrée  : l'alerte de l'agent Détection (features anormales).
Sortie  : une hypothèse JSON :
    {"hypothese": "eclipse", "confiance": 0.8, "explication": "...",
     "preuves_a_verifier": ["pairs_honnetes", ...], "sources_rag": [...], "mode": "llm (...)"}

Trois modes (variable EVA_LLM) :
  - "ollama" : un LLM LOCAL et gratuit (Ollama, défaut llama3.1:8b ; autre modèle : EVA_OLLAMA_MODEL).
               Rien ne sort du PC, pas de clé API.
  - "claude" : Claude (API Anthropic, clé dans la variable ANTHROPIC_API_KEY).
               Modèle : EVA_LLM_MODEL (défaut claude-opus-5-5 ; ex. claude-haiku-5-5, moins cher).
  - "off"    : sans LLM, un petit système expert (mode « règles »).
  "auto" (défaut) : Claude si une clé API existe, sinon Ollama s'il tourne, sinon les règles.
Dans les deux modes LLM, le modèle reçoit les documents trouvés par le RAG (rag/playbooks).
Les réponses du LLM sont mises en cache (data/llm_cache.json) : rejouer une expérience est instantané.

En DIRECT (agents/run.py), le LLM local met 20 à 60 s par appel, mais une fenêtre arrive toutes les
10 s. ARRIERE_PLAN = True : si la réponse n'est pas en cache, les règles répondent tout de suite et le
LLM travaille dans un autre thread (un seul appel à la fois). Sa réponse sert aux fenêtres suivantes de
même signature. Le champ « mode » dit toujours qui a répondu. Le replay (évaluation) n'utilise pas ça.

⚠ Le LLM propose et explique. Il ne confirme JAMAIS une attaque : c'est la règle (agent 4) qui décide.
"""

import hashlib
import json
import os
import sys
import threading

from common import ROOT
from correlation import PREUVES, preuves_pour

sys.path.insert(0, str(ROOT / "rag"))
from retriever import retrieve  # noqa: E402

MODEL = os.environ.get("EVA_LLM_MODEL", "claude-opus-5-5")
OLLAMA_MODEL = os.environ.get("EVA_OLLAMA_MODEL", "llama3.1:8b")
OLLAMA_URL = os.environ.get("EVA_OLLAMA_URL", "http://127.0.0.1:11434")
LLM_MODE = os.environ.get("EVA_LLM", "auto")  # auto | ollama | claude | off
CACHE_FILE = ROOT / "data" / "llm_cache.json"
ARRIERE_PLAN = False  # mis à True par agents/run.py en direct
THREADS_DIRECT = int(os.environ.get("EVA_OLLAMA_THREADS", "4"))  # en direct : ne pas prendre tout le CPU du labo
HYPOTHESES = ["eclipse", "dos_p2p", "rpc_flood", "normal"]

# Quelles features « pointent » vers quelle attaque (+1 = la feature monte, -1 = elle baisse)
SIGNES = {
    "eclipse": {"known_honest_ratio": -1, "unknown_peers": 1, "sync_lag": 1, "secs_since_block": 1, "peers_added": 1, "peers_removed": 1},
    "dos_p2p": {"p2p_ingress_bps": 1, "txpool_pending": 1, "cpu_pct": 1, "block_import_ms": 1, "p2p_serves_rate": 1, "p2p_dials_rate": 1},
    "rpc_flood": {"rpc_rps": 1, "rpc_heavy_ratio": 1, "rpc_error_rate": 1, "rpc_p95_ms": 1},
}

SYSTEM = """Tu es un analyste sécurité spécialisé dans les nœuds Ethereum (client Geth).
On te donne une ALERTE : les mesures anormales d'un nœud surveillé, comparées à sa baseline normale
(z-score = nombre d'écarts-types par rapport à la normale).
Ta tâche : proposer l'hypothèse la plus probable parmi "eclipse", "dos_p2p", "rpc_flood", "normal",
avec une confiance entre 0 et 1, une explication courte en français simple (2-3 phrases),
et la liste des preuves à vérifier, choisies UNIQUEMENT dans la liste donnée.
Une anomalie peut être bénigne (maintenance, redémarrage, pic légitime) : dans ce cas, dis "normal"
ou donne une confiance faible. Tu proposes une hypothèse ; tu ne confirmes jamais une attaque.
Appuie-toi sur les extraits de documentation fournis.
Réponds uniquement en JSON."""

SCHEMA = {
    "type": "object",
    "properties": {
        "hypothese": {"type": "string", "enum": HYPOTHESES},
        "confiance": {"type": "number"},
        "explication": {"type": "string"},
        "preuves_a_verifier": {"type": "array", "items": {"type": "string", "enum": list(PREUVES)}},
    },
    "required": ["hypothese", "confiance", "explication", "preuves_a_verifier"],
    "additionalProperties": False,
}

_llm_disabled_reason = None
_backend_choice = "?"
_client = None
_cache_lock = threading.Lock()
_thread_llm = None


# ---------------------------------------------------------------- mode « règles »


def interpret_rules(alerte: dict) -> dict:
    scores = {h: 0.0 for h in SIGNES}
    for f in alerte["top_features"]:
        for h, signes in SIGNES.items():
            sens = signes.get(f["feature"])
            if sens and f["z"] * sens > 0:
                scores[h] += abs(f["z"])
    total = sum(scores.values())
    best = max(scores, key=scores.get)
    if total == 0:
        return {"hypothese": "normal", "confiance": 0.3, "explication": "Aucune feature ne correspond à une attaque connue.",
                "preuves_a_verifier": []}
    confiance = round(min(0.95, scores[best] / total), 2)
    noms = ", ".join(f"{f['feature']} (z={f['z']})" for f in alerte["top_features"][:3])
    return {"hypothese": best, "confiance": confiance,
            "explication": f"Les mesures les plus anormales ({noms}) correspondent aux symptômes typiques de : {best}.",
            "preuves_a_verifier": preuves_pour(best)}


# ---------------------------------------------------------------- outils communs aux LLM


def _prompt(alerte, docs):
    alerte_txt = "\n".join(f"- {f['feature']} = {f['valeur']} (normale ≈ {f['normale']}, z = {f['z']})" for f in alerte["top_features"])
    preuves_txt = "\n".join(f"- {n} ({p[0]}, source {p[1]}) : {p[4]}" for n, p in PREUVES.items())
    docs_txt = "\n\n".join(f"[{d['source']}] {d['texte']}" for d in docs)
    return f"## Documentation (RAG)\n{docs_txt}\n\n## Preuves possibles\n{preuves_txt}\n\n## Alerte\n{alerte_txt}"


def _clean(result):
    """Garde-fou : le LLM ne peut proposer que des hypothèses et des preuves connues."""
    if result.get("hypothese") not in HYPOTHESES:
        result["hypothese"] = "normal"
    try:
        result["confiance"] = max(0.0, min(1.0, float(result.get("confiance", 0))))
    except (TypeError, ValueError):
        result["confiance"] = 0.0
    result["preuves_a_verifier"] = [p for p in result.get("preuves_a_verifier") or [] if p in PREUVES]
    result["explication"] = str(result.get("explication", ""))
    return result


def _niveau(z):
    """Niveau du z-score avec son signe : 1 (< 5σ), 2 (5-10σ), 3 (10-30σ), 4 (> 30σ)."""
    a = abs(z)
    lvl = 1 if a < 5 else 2 if a < 10 else 3 if a < 30 else 4
    return lvl if z >= 0 else -lvl


def signature(alerte):
    """La « signature » d'une alerte : ses 3 features les plus anormales + leur niveau.
    Deux alertes de même signature reçoivent la même réponse du LLM (cache) : ~175 appels au lieu de ~900."""
    return [(f["feature"], _niveau(f["z"])) for f in alerte["top_features"][:3]]


def _cache_key(alerte, model, use_rag):
    return hashlib.sha256(json.dumps([model, use_rag, signature(alerte)]).encode()).hexdigest()[:16]


_nouveaux_appels = 0


def _load_cache():
    try:
        with _cache_lock:
            return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _cached(model, alerte, use_rag, ask):
    key = _cache_key(alerte, model, use_rag)
    cache = _load_cache()
    if key in cache:
        return cache[key]
    global _nouveaux_appels
    result = _clean(ask())
    _nouveaux_appels += 1
    print(f"[interprétation] appel LLM n° {_nouveaux_appels} ({model}) -> {result['hypothese']} {result['confiance']}",
          file=sys.stderr, flush=True)
    cache = _load_cache()  # relu juste avant d'écrire
    cache[key] = result
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with _cache_lock:
        CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


def _demander_en_fond(model, alerte, use_rag, ask):
    """Direct : lance l'appel LLM dans un thread. Un seul à la fois : sinon on ne fait rien, pas de file d'attente."""
    global _thread_llm

    def travail():
        global _llm_disabled_reason
        try:
            _cached(model, alerte, use_rag, ask)
        except Exception as e:
            _llm_disabled_reason = f"{type(e).__name__}: {str(e)[:120]}"
            print(f"[interprétation] LLM indisponible ({_llm_disabled_reason}) -> mode règles", file=sys.stderr)

    if _thread_llm is None or not _thread_llm.is_alive():
        _thread_llm = threading.Thread(target=travail, daemon=True)
        _thread_llm.start()


# ---------------------------------------------------------------- mode « ollama » (local)


def _ask_ollama(alerte, docs):
    import requests

    r = requests.post(f"{OLLAMA_URL}/api/chat", timeout=600, json={
        "model": OLLAMA_MODEL, "stream": False, "format": SCHEMA,  # sortie JSON forcée par le schéma
        "options": {"temperature": 0, "num_ctx": 4096, **({"num_thread": THREADS_DIRECT} if ARRIERE_PLAN else {})},
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": _prompt(alerte, docs)}]})
    r.raise_for_status()
    return json.loads(r.json()["message"]["content"])


# ---------------------------------------------------------------- mode « claude » (API)


def _ask_claude(alerte, docs):
    global _client
    import anthropic

    if _client is None:
        _client = anthropic.Anthropic(max_retries=1, timeout=60)
    response = _client.beta.messages.create(
        model=MODEL,
        max_tokens=4000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # si le modèle refuse, un autre modèle reprend la requête
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=SYSTEM,
        messages=[{"role": "user", "content": _prompt(alerte, docs)}],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("refus du modèle")
    return json.loads(next(b.text for b in response.content if b.type == "text"))


def _backend():
    """Quel LLM utiliser ? (None = mode règles)"""
    if LLM_MODE in ("ollama", "claude"):
        return LLM_MODE
    if LLM_MODE != "auto":
        return None
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "claude"
    try:
        import requests
        requests.get(f"{OLLAMA_URL}/api/version", timeout=2).raise_for_status()
        return "ollama"
    except Exception:
        return None


# ---------------------------------------------------------------- l'agent


def interpret(alerte: dict, use_rag: bool = True) -> dict:
    global _llm_disabled_reason, _backend_choice
    query = " ".join(f["feature"].replace("_", " ") for f in alerte["top_features"])
    docs = retrieve(query, k=4) if use_rag else []
    sources = sorted({d["source"] for d in docs})

    if _backend_choice == "?":
        _backend_choice = _backend()
    if _backend_choice and _llm_disabled_reason is None:
        try:
            if _backend_choice == "ollama":
                model, mode, ask = f"ollama:{OLLAMA_MODEL}", f"llm (ollama {OLLAMA_MODEL})", lambda: _ask_ollama(alerte, docs)
            else:
                model, mode, ask = MODEL, f"llm ({MODEL})", lambda: _ask_claude(alerte, docs)
            if ARRIERE_PLAN and _cache_key(alerte, model, use_rag) not in _load_cache():
                _demander_en_fond(model, alerte, use_rag, ask)
                return {**interpret_rules(alerte), "sources_rag": sources, "mode": "regles (le LLM réfléchit)"}
            hyp = _cached(model, alerte, use_rag, ask)
            return {**hyp, "sources_rag": sources, "mode": mode}
        except Exception as e:  # pas de clé, pas de serveur, refus... -> mode règles pour la suite
            _llm_disabled_reason = f"{type(e).__name__}: {str(e)[:120]}"
            print(f"[interprétation] LLM indisponible ({_llm_disabled_reason}) -> mode règles", file=sys.stderr)
    return {**interpret_rules(alerte), "sources_rag": sources, "mode": "regles"}
