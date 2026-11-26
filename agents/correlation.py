"""
Agent 3 — CORRÉLATION : il MESURE les preuves.

Entrée  : l'hypothèse (eclipse, dos_p2p, rpc_flood) + l'historique des fenêtres.
Sortie  : un paquet de preuves. Chaque preuve =
          {preuve, source, valeur, baseline, condition, vraie_maintenant, vraie_avant, vraie}

Ce sont des fonctions Python simples qui calculent : le LLM ne peut pas inventer une preuve.
Une preuve est « vraie » si sa condition est vraie sur 2 fenêtres de suite (persistance).

La matrice des preuves vient du plan (section 6.3), adaptée aux features du collecteur.
"""

import math

from common import num

PERIODE_BLOC_S = 5


def _mean(b, f):
    return b["features"][f]["mean"]


def _sigma(b, f):
    return b["features"][f]["std_eff"]


# nom -> (attaque, source, feature, condition(valeur, fenêtre, baseline), texte de la condition)
PREUVES = {
    # --- Eclipse ---
    "pairs_honnetes": ("eclipse", "P2P", "known_honest_ratio",
                       lambda v, w, b: num(w, "peers") >= 2 and v < 0.2,
                       "< 20 % de pairs honnêtes connus (avec des pairs présents)"),
    "pairs_inconnus": ("eclipse", "P2P", "unknown_peers",
                       lambda v, w, b: v >= 3, ">= 3 pairs inconnus"),
    "churn_pairs": ("eclipse", "P2P", "peers_added",
                    lambda v, w, b: v + num(w, "peers_removed") > _mean(b, "peers_added") + _mean(b, "peers_removed") + 3 * _sigma(b, "peers_added"),
                    "pairs gagnés + perdus > moyenne + 3σ"),
    "retard_sync": ("eclipse", "CHAIN", "sync_lag",
                    lambda v, w, b: v > 3, "> 3 blocs de retard sur le nœud référence"),
    "pas_de_nouveau_bloc": ("eclipse", "CHAIN", "secs_since_block",
                            lambda v, w, b: v > 3 * PERIODE_BLOC_S, f"> {3 * PERIODE_BLOC_S} s sans nouveau bloc"),
    # --- DoS P2P ---
    "trafic_p2p_entrant": ("dos_p2p", "P2P", "p2p_ingress_bps",
                           lambda v, w, b: v > _mean(b, "p2p_ingress_bps") + 3 * _sigma(b, "p2p_ingress_bps"),
                           "> moyenne + 3σ"),
    "txpool_pleine": ("dos_p2p", "P2P", "txpool_pending",
                      lambda v, w, b: v > _mean(b, "txpool_pending") + 3 * _sigma(b, "txpool_pending"),
                      "> moyenne + 3σ"),
    "cpu_eleve": ("dos_p2p", "SYS", "cpu_pct",
                  lambda v, w, b: v > _mean(b, "cpu_pct") + 3 * _sigma(b, "cpu_pct"), "> moyenne + 3σ"),
    "latence_rpc": ("dos_p2p", "RPC", "rpc_p95_ms",
                    lambda v, w, b: v > 2 * max(_mean(b, "rpc_p95_ms"), 1), "p95 > 2 × normale"),
    "import_lent": ("dos_p2p", "CHAIN", "block_import_ms",
                    lambda v, w, b: v > 2 * max(_mean(b, "block_import_ms"), 1), "> 2 × normale"),
    "connexions_entrantes": ("dos_p2p", "P2P", "p2p_serves_rate",
                             lambda v, w, b: v > _mean(b, "p2p_serves_rate") + 3 * _sigma(b, "p2p_serves_rate"),
                             "connexions entrantes/s > moyenne + 3σ"),
    # --- RPC flood ---
    "requetes_rpc": ("rpc_flood", "RPC", "rpc_rps",
                     lambda v, w, b: v > _mean(b, "rpc_rps") + 3 * _sigma(b, "rpc_rps"), "> moyenne + 3σ"),
    "methodes_lourdes": ("rpc_flood", "RPC", "rpc_heavy_ratio",
                         lambda v, w, b: v > 0.5, "> 50 % de méthodes lourdes"),
    "erreurs_rpc": ("rpc_flood", "RPC", "rpc_error_rate",
                    lambda v, w, b: v > 0.05, "> 5 % d'erreurs"),
    "latence_rpc_flood": ("rpc_flood", "RPC", "rpc_p95_ms",
                          lambda v, w, b: v > 2 * max(_mean(b, "rpc_p95_ms"), 1), "p95 > 2 × normale"),
    "p2p_normal": ("rpc_flood", "P2P", "p2p_ingress_bps",
                   lambda v, w, b: v <= _mean(b, "p2p_ingress_bps") + 3 * _sigma(b, "p2p_ingress_bps"),
                   "trafic P2P normal (contre-preuve d'un DoS P2P)"),
}


def preuves_pour(hypothese: str):
    return [name for name, p in PREUVES.items() if p[0] == hypothese]


def _check(name, window, baseline):
    _, _, feature, cond, _ = PREUVES[name]
    value = num(window, feature)
    if math.isnan(value):
        return False, value
    try:
        return bool(cond(value, window, baseline)), value
    except (TypeError, ValueError):
        return False, value


def correlate(hypothese: str, demandees, history, baseline, sources_off=(), persistance=True):
    """Mesure les preuves demandées sur la fenêtre actuelle et la précédente."""
    noms = [p for p in (demandees or preuves_pour(hypothese)) if p in PREUVES]
    if not noms:
        noms = preuves_pour(hypothese)
    current = history[-1]
    previous = history[-2] if len(history) >= 2 else None
    paquet = []
    for name in noms:
        attaque, source, feature, _, texte = PREUVES[name]
        if source in sources_off:
            continue
        now, value = _check(name, current, baseline)
        before = _check(name, previous, baseline)[0] if previous is not None else False
        paquet.append({
            "preuve": name, "attaque": attaque, "source": source, "feature": feature,
            "valeur": None if math.isnan(value) else round(value, 3),
            "baseline": round(baseline["features"][feature]["mean"], 3),
            "condition": texte,
            "vraie_maintenant": now, "vraie_avant": before,
            "vraie": now and (before or not persistance),
        })
    return paquet
