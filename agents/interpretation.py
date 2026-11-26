"""
Agent 2 — INTERPRÉTATION (LLM + RAG) : il propose une HYPOTHÈSE.

Entrée  : l'alerte de l'agent Détection (features anormales).
Sortie  : une hypothèse JSON :
    {"hypothese": "eclipse", "confiance": 0.8, "explication": "...",
     "preuves_a_verifier": ["pairs_honnetes", ...], "sources_rag": [...], "mode": "llm"}

Deux modes :
  - "llm"    : Claude (API Anthropic) + documents trouvés par le RAG (rag/playbooks).
               Modèle : variable EVA_LLM_MODEL (défaut claude-opus-5-5 ; ex. claude-haiku-5-5, moins cher).
  - "regles" : sans LLM (pas de clé API, pas d'Internet, ou EVA_LLM=off) : un petit système expert.
Les réponses du LLM sont mises en cache (data/llm_cache.json) : rejouer une expérience ne coûte rien.

⚠ Le LLM propose et explique. Il ne confirme JAMAIS une attaque : c'est la règle (agent 4) qui décide.
"""

import hashlib
import json
import os
import sys

from common import ROOT
from correlation import PREUVES, preuves_pour

sys.path.insert(0, str(ROOT / "rag"))
from retriever import retrieve  # noqa: E402

MODEL = os.environ.get("EVA_LLM_MODEL", "claude-opus-5-5")
LLM_MODE = os.environ.get("EVA_LLM", "auto")  # auto | off
CACHE_FILE = ROOT / "data" / "llm_cache.json"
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
Appuie-toi sur les extraits de documentation fournis."""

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
_client = None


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


# ---------------------------------------------------------------- mode « llm »


def _cache_key(alerte):
    sig = [(f["feature"], round(f["z"])) for f in alerte["top_features"]]
    return hashlib.sha256(json.dumps([MODEL, sig]).encode()).hexdigest()[:16]


def _load_cache():
    try:
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def interpret_llm(alerte: dict, docs: list) -> dict:
    global _client
    import anthropic

    cache = _load_cache()
    key = _cache_key(alerte)
    if key in cache:
        return cache[key]

    if _client is None:
        _client = anthropic.Anthropic(max_retries=1, timeout=60)
    alerte_txt = "\n".join(f"- {f['feature']} = {f['valeur']} (normale ≈ {f['normale']}, z = {f['z']})" for f in alerte["top_features"])
    preuves_txt = "\n".join(f"- {n} ({p[0]}, source {p[1]}) : {p[4]}" for n, p in PREUVES.items())
    docs_txt = "\n\n".join(f"[{d['source']}] {d['texte']}" for d in docs)
    response = _client.beta.messages.create(
        model=MODEL,
        max_tokens=4000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # si le modèle refuse, un autre modèle reprend la requête
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=SYSTEM,
        messages=[{"role": "user", "content":
                   f"## Documentation (RAG)\n{docs_txt}\n\n## Preuves possibles\n{preuves_txt}\n\n## Alerte\n{alerte_txt}"}],
    )
    if response.stop_reason == "refusal":
        raise RuntimeError("refus du modèle")
    text = next(b.text for b in response.content if b.type == "text")
    result = json.loads(text)
    result["confiance"] = max(0.0, min(1.0, float(result["confiance"])))
    cache[key] = result
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return result


# ---------------------------------------------------------------- l'agent


def interpret(alerte: dict, use_rag: bool = True) -> dict:
    global _llm_disabled_reason
    query = " ".join(f["feature"].replace("_", " ") for f in alerte["top_features"])
    docs = retrieve(query, k=4) if use_rag else []
    sources = sorted({d["source"] for d in docs})

    if LLM_MODE != "off" and _llm_disabled_reason is None:
        try:
            return {**interpret_llm(alerte, docs), "sources_rag": sources, "mode": f"llm ({MODEL})"}
        except Exception as e:  # pas de clé, pas d'Internet, refus... -> mode règles pour la suite
            _llm_disabled_reason = f"{type(e).__name__}: {str(e)[:120]}"
            print(f"[interprétation] LLM indisponible ({_llm_disabled_reason}) -> mode règles", file=sys.stderr)
    return {**interpret_rules(alerte), "sources_rag": sources, "mode": "regles"}
