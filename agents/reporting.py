"""
Agent 5 — RESTITUTION : le rapport affiché dans le dashboard.

Entrée  : tout l'état (alerte, hypothèse, preuves, décision).
Sortie  : un rapport court + des recommandations.
"""

NOMS = {"eclipse": "Eclipse attack", "dos_p2p": "DoS par flooding P2P", "rpc_flood": "RPC flooding", "normal": "aucune attaque"}

RECOMMANDATIONS = {
    "eclipse": [
        "Ajouter des pairs de confiance (static / trusted peers, --bootnodes fiables).",
        "Augmenter la diversité des pairs sortants (sous-réseaux, clients différents).",
        "Comparer la tête de chaîne avec une source externe indépendante.",
        "Retirer les pairs inconnus suspects (admin_removePeer) et relancer la découverte.",
    ],
    "dos_p2p": [
        "Bannir / retirer les pairs fautifs (admin_removePeer), firewall sur les IP sources.",
        "Limiter le débit des connexions entrantes.",
        "Ajuster les limites de la txpool (prix minimum, slots par compte).",
    ],
    "rpc_flood": [
        "Fermer le RPC public, ajouter du rate limiting (nginx) et une authentification.",
        "Désactiver les méthodes lourdes (debug_*) et limiter la plage de eth_getLogs.",
    ],
}


def report(state: dict) -> dict:
    hyp = state.get("hypothese") or {}
    dec = state.get("decision") or {}
    paquet = state.get("preuves") or []
    nom = NOMS.get(hyp.get("hypothese"), hyp.get("hypothese", "?"))
    lignes = [f"{'✔' if p['vraie'] else '✘'} {p['preuve']} ({p['source']}) : {p['valeur']} — {p['condition']}" for p in paquet]

    if dec.get("decision") == "CONFIRMÉE":
        titre = f"ATTAQUE CONFIRMÉE : {nom}"
        resume = (f"{dec['preuves_vraies']} preuves sur {dec['preuves_total']} sont vraies, "
                  f"venant de {len(dec['sources'])} sources ({', '.join(dec['sources'])}), sur 2 fenêtres de suite.")
        recos = RECOMMANDATIONS.get(hyp.get("hypothese"), [])
    else:
        titre = f"NON CONFIRMÉE — anomalie à surveiller (hypothèse : {nom})"
        resume = (f"Seulement {dec.get('preuves_vraies', 0)} preuve(s) vraie(s) sur {dec.get('preuves_total', 0)} "
                  f"(sources : {', '.join(dec.get('sources', [])) or 'aucune'}). La règle n'est pas respectée : "
                  "ce n'est probablement pas une attaque (faux positif évité).")
        recos = ["Continuer à surveiller. Aucune action de défense nécessaire pour l'instant."]
    return {"titre": titre, "resume": resume, "explication_llm": hyp.get("explication", ""),
            "preuves": lignes, "recommandations": recos}
