"""
Dashboard EVA-Guard (Streamlit).

    .venv\\Scripts\\streamlit run dashboard\\app.py

Onglets :
  1. En direct  : l'état du nœud victime + les courbes + la timeline des décisions B1 / B2 / EVA-Guard
  2. Incident   : la dernière anomalie : hypothèse du LLM, preuves ✔/✘, décision, rapport
  3. Résultats  : comparaison B1 / B2 / EVA-Guard par épisode (données rejouées)
"""

import json
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agents"))
sys.path.insert(0, str(ROOT / "evaluation"))
DECISIONS = ROOT / "data" / "decisions.jsonl"
REPLAY = ROOT / "data" / "replay_decisions.jsonl"

st.set_page_config(page_title="EVA-Guard", page_icon="🛡️", layout="wide")


def read_jsonl(path: Path, last: int = 720):
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()[-last:]
    return [json.loads(l) for l in lines if l.strip()]


STATUS = {
    "CONFIRMÉE": ("#c0392b", "🚨 ATTAQUE CONFIRMÉE"),
    "NON CONFIRMÉE": ("#d4a017", "⚠️ Anomalie à surveiller — NON CONFIRMÉE"),
    "normal": ("#2e8b57", "✅ Normal"),
}


def status_card(rec):
    color, text = STATUS.get(rec["decision"], STATUS["normal"])
    hyp = (rec.get("hypothese") or {}).get("hypothese")
    sub = f"Hypothèse : <b>{hyp}</b> · " if hyp else ""
    st.markdown(
        f"<div style='background:{color};color:white;padding:18px 24px;border-radius:12px'>"
        f"<div style='font-size:26px;font-weight:700'>{text}</div>"
        f"<div style='opacity:.9'>{sub}fenêtre {rec['timestamp']} · scénario {rec['scenario']} / {rec['phase']}</div></div>",
        unsafe_allow_html=True)


def live_tab(records):
    df = pd.DataFrame([{**r["mesures"], "time": pd.to_datetime(r["timestamp"]), "b1": r["b1"], "b2": r["b2"], "eva": r["eva"],
                        "phase": r["phase"], "scenario": r["scenario"]} for r in records])
    last = df.iloc[-1]
    c = st.columns(6)
    c[0].metric("Pairs", f"{last['peers']:.0f}" if pd.notna(last["peers"]) else "—")
    c[1].metric("Pairs honnêtes", f"{last['known_honest_ratio']:.0%}" if pd.notna(last["known_honest_ratio"]) else "—")
    c[2].metric("Retard de sync", f"{last['sync_lag']:.0f} blocs" if pd.notna(last["sync_lag"]) else "—")
    c[3].metric("CPU", f"{last['cpu_pct']:.1f} %" if pd.notna(last["cpu_pct"]) else "—")
    c[4].metric("Txpool", f"{last['txpool_pending']:.0f}" if pd.notna(last["txpool_pending"]) else "—")
    c[5].metric("RPC p95", f"{last['rpc_p95_ms']:.1f} ms" if pd.notna(last["rpc_p95_ms"]) else "—")

    fig = make_subplots(rows=3, cols=2, shared_xaxes=True, vertical_spacing=0.08,
                        subplot_titles=("P2P — pairs (total / inconnus)", "P2P — % de pairs honnêtes",
                                        "Chaîne — retard de sync (blocs)", "P2P — trafic entrant (octets/s)",
                                        "Système — CPU (%)", "RPC — latence p95 (ms)"))
    courbes = [("peers", 1, 1, "pairs"), ("unknown_peers", 1, 1, "inconnus"), ("known_honest_ratio", 1, 2, "honnêtes"),
               ("sync_lag", 2, 1, "retard"), ("p2p_ingress_bps", 2, 2, "P2P entrant"),
               ("cpu_pct", 3, 1, "CPU"), ("rpc_p95_ms", 3, 2, "RPC p95")]
    for y, r, col, name in courbes:
        fig.add_trace(go.Scatter(x=df["time"], y=df[y], name=name, mode="lines"), row=r, col=col)
    fig.update_layout(height=620, showlegend=False, margin=dict(t=40, b=10, l=10, r=10))
    st.plotly_chart(fig, use_container_width=True, key="courbes")

    st.subheader("Qui crie « attaque » ?")
    tl = go.Figure()
    for i, (key, name, color) in enumerate((("b1", "B1 : ML seul", "#9aa3b2"), ("b2", "B2 : ML + LLM", "#6a4fb3"),
                                             ("eva", "EVA-Guard", "#c0392b"))):
        hits = df[df[key]]
        tl.add_trace(go.Scatter(x=hits["time"], y=[name] * len(hits), mode="markers", name=name,
                                marker=dict(size=11, color=color, symbol="square")))
    active = df[df["phase"] == "active"]
    if len(active):
        tl.add_vrect(x0=active["time"].min(), x1=active["time"].max(), fillcolor="orange", opacity=0.12, line_width=0,
                     annotation_text=f"phase active : {active['scenario'].iloc[-1]}", annotation_position="top left")
    tl.update_layout(height=230, showlegend=False, margin=dict(t=30, b=10, l=10, r=10),
                     xaxis=dict(range=[df["time"].min(), df["time"].max()]))
    st.plotly_chart(tl, use_container_width=True, key="timeline")


def incident_tab(records):
    incidents = [r for r in records if r.get("alerte")]
    if not incidents:
        st.info("Aucune anomalie détectée pour l'instant.")
        return
    confirmed = [r for r in incidents if r["eva"]]
    rec = confirmed[-1] if confirmed and st.toggle("Montrer la dernière attaque CONFIRMÉE", value=False, key="voir_confirmee") else incidents[-1]
    st.caption(f"Fenêtre {rec['timestamp']} · scénario {rec['scenario']} / {rec['phase']}")

    a, b = st.columns(2)
    with a:
        st.markdown("#### 1. Alerte (agent Détection)")
        al = rec["alerte"]
        st.write(f"Score d'anomalie : **{al['score']}** ({al['methode']})")
        st.dataframe(pd.DataFrame(al["top_features"]), hide_index=True, use_container_width=True)
    with b:
        st.markdown("#### 2. Hypothèse (agent Interprétation)")
        hyp = rec["hypothese"]
        st.write(f"**{hyp['hypothese']}** — confiance {hyp['confiance']:.0%} — mode `{hyp.get('mode')}`")
        st.write(hyp.get("explication", ""))
        st.caption("Documents RAG : " + (", ".join(hyp.get("sources_rag", [])) or "aucun"))

    st.markdown("#### 3. Preuves mesurées (agent Corrélation)")
    if rec["preuves"]:
        st.dataframe(pd.DataFrame([{"": "✅" if p["vraie"] else "❌", "preuve": p["preuve"], "source": p["source"],
                                    "valeur": p["valeur"], "normale": p["baseline"], "condition": p["condition"],
                                    "fenêtre actuelle": p["vraie_maintenant"], "fenêtre d'avant": p["vraie_avant"]}
                                   for p in rec["preuves"]]), hide_index=True, use_container_width=True)
    else:
        st.write("Aucune preuve à vérifier (hypothèse « normal »).")

    dec = rec["confirmation"]
    st.markdown("#### 4. Décision (agent Confirmation — règle fixe)")
    color = "#c0392b" if rec["eva"] else "#d4a017"
    st.markdown(f"<div style='border-left:6px solid {color};padding:8px 14px'><b>{dec.get('decision')}</b> — "
                f"{dec.get('preuves_vraies')} preuve(s) vraie(s) sur {dec.get('preuves_total')}, sources : "
                f"{', '.join(dec.get('sources', [])) or 'aucune'}<br><small>Règle : {dec.get('regle')}</small></div>",
                unsafe_allow_html=True)

    st.markdown("#### 5. Rapport (agent Restitution)")
    rep = rec["rapport"]
    st.markdown(f"**{rep['titre']}**  \n{rep['resume']}")
    st.markdown("**Recommandations :**\n" + "\n".join(f"- {r}" for r in rep["recommandations"]))


def results_tab():
    from metrics import metrics
    from run import episodes

    records = read_jsonl(REPLAY, last=10**7)
    if not records:
        st.info("Pas encore de résultats. Lance : `.venv\\Scripts\\python agents\\run.py --replay`")
        return
    ep = episodes(records)
    if ep.empty:
        st.info("Aucun épisode d'expérience dans les données rejouées.")
        return
    st.markdown("#### Comparaison des 3 configurations (par épisode)")
    st.dataframe(metrics(ep), hide_index=True, use_container_width=True)
    st.markdown("#### Détail des épisodes")
    st.dataframe(ep, hide_index=True, use_container_width=True)
    st.caption("Le but : EVA-Guard garde un Recall proche de B1, avec beaucoup moins de faux positifs (FPR). "
               "Le prix : un délai de confirmation un peu plus long.")


st.title("🛡️ EVA-Guard")
st.caption("Le LLM propose · les outils mesurent · la règle décide")


@st.fragment(run_every=5)
def live_view():
    records = read_jsonl(DECISIONS)
    if not records:
        st.warning("Aucune décision pour l'instant. Lance `.venv\\Scripts\\python agents\\run.py` (mode live).")
        return
    status_card(records[-1])
    t1, t2 = st.tabs(["📈 En direct", "🔎 Incident"])
    with t1:
        live_tab(records)
    with t2:
        incident_tab(records)


live_view()
st.divider()
with st.expander("📊 Résultats : B1 vs B2 vs EVA-Guard", expanded=False):
    results_tab()
