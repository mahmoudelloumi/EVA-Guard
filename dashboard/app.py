"""
Dashboard EVA-Guard (Streamlit).

    .venv\\Scripts\\streamlit run dashboard\\app.py

Onglets :
  1. En direct  : l'état du nœud victime + les courbes (CSV du collecteur) + la timeline des décisions B1 / B2 / EVA-Guard
  2. Incident   : la dernière anomalie : hypothèse du LLM, preuves ✔/✘, décision, rapport
  3. Aide       : le sens de chaque élément
  En bas, Résultats : comparaison B1 / B2 / EVA-Guard par épisode (données rejouées)
"""

import json
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agents"))
sys.path.insert(0, str(ROOT / "evaluation"))
from common import load_baseline  # noqa: E402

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


TZ = datetime.now().astimezone().tzinfo  # heure du PC (les données sont en UTC)
BLEU, ORANGE, GRIS = "#3987e5", "#d95926", "#8a8f98"
CSV_COLS = ["timestamp", "ts", "run_id", "scenario", "phase", "peers", "known_honest_ratio", "unknown_peers", "sync_lag",
            "p2p_ingress_bps", "cpu_pct", "txpool_pending", "rpc_p95_ms"]
# Courbes figées : la souris montre les valeurs, mais ne zoome pas et ne sélectionne rien
PLOTLY_CONFIG = {"displayModeBar": False, "scrollZoom": False, "doubleClick": False, "showAxisDragHandles": False}


def heure(timestamp):
    return pd.to_datetime(timestamp, utc=True).tz_convert(TZ).strftime("%H:%M:%S")


def duree(s):
    return f"{s:.0f} s" if s < 90 else f"{s / 60:.0f} min" if s < 5400 else f"{s / 3600:.0f} h"


def status_card(rec):
    color, text = STATUS.get(rec["decision"], STATUS["normal"])
    hyp = (rec.get("hypothese") or {}).get("hypothese")
    qui = "LLM" if str((rec.get("hypothese") or {}).get("mode")).startswith("llm") else "règles"
    sub = f"Hypothèse : <b>{hyp}</b> (proposée par : {qui}) · " if hyp else ""
    st.markdown(
        f"<div style='background:{color};color:white;padding:18px 24px;border-radius:12px'>"
        f"<div style='font-size:26px;font-weight:700'>{text}</div>"
        f"<div style='opacity:.9'>{sub}fenêtre de {heure(rec['timestamp'])} · scénario {rec['scenario']} / {rec['phase']}</div></div>",
        unsafe_allow_html=True)


def read_live():
    """Les mesures en direct : le CSV du collecteur (sans attendre les agents)."""
    files = sorted((ROOT / "data" / "raw").glob("collect_*.csv"), key=lambda f: f.stat().st_mtime)
    if not files:
        return pd.DataFrame(columns=CSV_COLS)
    try:
        return pd.read_csv(files[-1], usecols=CSV_COLS)
    except (pd.errors.EmptyDataError, pd.errors.ParserError, ValueError, OSError):  # fichier en cours d'écriture
        return pd.DataFrame(columns=CSV_COLS)


def freshness(live, records):
    """Dit clairement si l'écran est à jour."""
    now = time.time()
    if live.empty or now - live["ts"].iloc[-1] > 40:
        depuis = f" (dernière mesure il y a {duree(now - live['ts'].iloc[-1])})" if len(live) else ""
        st.warning(f"Pas de mesure en direct{depuis}. Lance `collector\\rpc_proxy.py` puis `collector\\collector.py`.")
        return
    age = now - records[-1]["ts"]
    if age > 40:
        attente = int((live["ts"] > records[-1]["ts"] + 1).sum())
        st.info(f"Les courbes sont **en direct**. La décision affichée a **{duree(age)} de retard** : "
                f"{attente} fenêtre(s) attendent les agents (relance `agents/run.py` pour vider la file).")


def with_gaps(df):
    """Coupe la ligne quand il n'y a pas de mesure pendant plus de 30 s (au lieu de tracer un faux trait)."""
    trous = df[df["ts"].diff() > 30].copy()
    if trous.empty:
        return df
    trous["time"] -= pd.Timedelta(seconds=1)
    trous[[c for c in trous.columns if c not in ("time", "ts")]] = None
    return pd.concat([df, trous]).sort_values("time")


def add_active_bands(fig, df):
    for run_id, g in df[df["phase"] == "active"].groupby("run_id"):
        fig.add_vrect(x0=g["time"].min() - pd.Timedelta(seconds=10), x1=g["time"].max(), fillcolor="orange", opacity=0.13, line_width=0)


def freeze(fig, height, x_range, margin_top=10):
    fig.update_layout(height=height, margin=dict(t=margin_top, b=10, l=10, r=10), dragmode=False, hovermode="x unified",
                      uirevision="fixe", legend=dict(orientation="h", y=1.18, x=0))
    fig.update_xaxes(range=x_range, fixedrange=True, tickformat="%H:%M", hoverformat="%H:%M:%S", showgrid=False)
    fig.update_yaxes(fixedrange=True, gridcolor="rgba(128,128,128,.2)", zeroline=False)
    return fig


def seuils():
    b = load_baseline()["features"]
    haut = lambda f: b[f]["mean"] + 3 * b[f]["std_eff"]  # noqa: E731
    return {"trafic": haut("p2p_ingress_bps"), "cpu": haut("cpu_pct"), "rpc": 2 * max(b["rpc_p95_ms"]["mean"], 1)}


def courbe(df, series, x_range, key, titre, aide, seuil=None, y_max=None, fmt=".1f", tickformat=None):
    """series = [(colonne, nom, couleur)] ; seuil = (valeur, texte)."""
    with st.container(border=True):
        st.markdown(f"**{titre}**")
        st.caption(aide)
        data, fig = with_gaps(df), go.Figure()
        for col, nom, couleur in series:
            fig.add_trace(go.Scatter(x=data["time"], y=data[col], name=nom, mode="lines+markers", marker=dict(size=4),
                                     line=dict(color=couleur, width=2), hovertemplate="%{y:" + fmt + "}"))
        add_active_bands(fig, df)
        haut = max([df[c].max() for c, *_ in series] + [y_max or 0])
        if seuil:
            fig.add_hline(y=seuil[0], line=dict(color=GRIS, width=1.5, dash="dash"), annotation_text=seuil[1],
                          annotation_position="top left", annotation_font_color=GRIS)
            haut = max(haut, seuil[0] * 1.25)
        freeze(fig, 210, x_range)
        fig.update_layout(showlegend=len(series) > 1)
        fig.update_yaxes(range=[0, haut * 1.1 if pd.notna(haut) and haut > 0 else 1], tickformat=tickformat)
        st.plotly_chart(fig, width="stretch", key=key, config=PLOTLY_CONFIG, alt=titre)


def live_tab(live, records):
    if live.empty:
        st.info("Pas encore de mesures.")
        return
    minutes = st.segmented_control("Période affichée", [5, 15, 30, 60], default=15, format_func=lambda m: f"{m} min",
                                   key="periode", required=True)
    live = live.copy()
    live["time"] = pd.to_datetime(live["timestamp"], utc=True).dt.tz_convert(TZ).dt.tz_localize(None)
    fin = live["time"].iloc[-1]
    debut = fin - pd.Timedelta(minutes=minutes)
    df = live[live["time"] >= debut]
    x_range = [debut, fin + pd.Timedelta(seconds=5)]
    last = df.iloc[-1]

    def val(col, fmt):
        return fmt.format(last[col]) if pd.notna(last[col]) else "—"

    c = st.columns(6)
    c[0].metric("Pairs", val("peers", "{:.0f}"), help="Nombre de voisins de la victime. Normal : 5.")
    c[1].metric("Pairs honnêtes", val("known_honest_ratio", "{:.0%}"), help="Part des voisins connus et sûrs. Normal : 100 %.")
    c[2].metric("Retard de sync", val("sync_lag", "{:.0f} blocs"), help="Blocs de retard sur le nœud référence. Normal : 0 ou 1.")
    c[3].metric("CPU", val("cpu_pct", "{:.1f} %"), help="Travail du processeur pour la victime (100 % = un cœur). Normal : environ 1 %.")
    c[4].metric("Txpool", val("txpool_pending", "{:.0f}"), help="Transactions en attente. Normal : quelques-unes.")
    c[5].metric("RPC p95", val("rpc_p95_ms", "{:.1f} ms"), help="95 % des réponses arrivent en moins de ce temps. Normal : environ 3 ms.")
    st.caption("Zone orange = moment où le scénario est actif. Tirets gris = limite anormale. Passe la souris pour lire une valeur.")

    s = seuils()
    g, d = st.columns(2)
    with g:
        courbe(df, [("peers", "tous les pairs", BLEU), ("unknown_peers", "pairs inconnus", ORANGE)], x_range, "c_pairs",
               "P2P — nombre de pairs", "Normal : 5 pairs, 0 inconnu. Eclipse : les inconnus montent.",
               seuil=(3, "3 inconnus"), y_max=6, fmt=".0f")
        courbe(df, [("sync_lag", "retard", BLEU)], x_range, "c_retard", "Chaîne — retard de synchronisation (blocs)",
               "Normal : 0 ou 1. Eclipse : il monte, car la victime ne reçoit plus les blocs.", seuil=(3, "limite : 3 blocs"), fmt=".0f")
        courbe(df, [("cpu_pct", "CPU", BLEU)], x_range, "c_cpu", "Système — CPU (%)",
               "Normal : environ 1 %. Surtout utile pour le DoS.", seuil=(s["cpu"], f"limite : {s['cpu']:.0f} %"))
    with d:
        courbe(df, [("known_honest_ratio", "honnêtes", BLEU)], x_range, "c_honnetes", "P2P — part de pairs honnêtes",
               "Normal : 100 %. Eclipse : descend vers 0 %.", seuil=(0.2, "limite : 20 %"), y_max=1, fmt=".0%", tickformat=".0%")
        courbe(df, [("p2p_ingress_bps", "trafic", BLEU)], x_range, "c_trafic", "P2P — trafic entrant (octets/s)",
               "Normal : quelques centaines. DoS ou Eclipse : il monte.", seuil=(s["trafic"], f"limite : {s['trafic']:.0f}"), fmt=".0f")
        courbe(df, [("rpc_p95_ms", "latence", BLEU)], x_range, "c_rpc", "RPC — temps de réponse p95 (ms)",
               "Normal : environ 3 ms. Plus haut = la victime répond lentement.", seuil=(s["rpc"], f"limite : {s['rpc']:.0f} ms"))

    with st.container(border=True):
        st.markdown("**Qui crie « attaque » ?**")
        st.caption("Un carré = le système dit « attaque » pour cette fenêtre de 10 s. Le but d'EVA-Guard : pas de carré pendant un piège.")
        dec = pd.DataFrame([{k: r[k] for k in ("timestamp", "b1", "b2", "eva")} for r in records])
        dec["time"] = pd.to_datetime(dec["timestamp"], utc=True).dt.tz_convert(TZ).dt.tz_localize(None)
        dec, tl = dec[dec["time"] >= debut], go.Figure()
        noms = (("b1", "B1 : ML seul", "#9aa3b2"), ("b2", "B2 : ML + LLM", "#9085e9"), ("eva", "EVA-Guard", "#e34948"))
        for key, nom, color in noms:
            hits = dec[dec[key]]
            tl.add_trace(go.Scatter(x=hits["time"], y=[nom] * len(hits), mode="markers", name=nom,
                                    marker=dict(size=11, color=color, symbol="square"), hovertemplate="attaque"))
        add_active_bands(tl, df)
        freeze(tl, 190, x_range)
        tl.update_layout(showlegend=False)
        tl.update_yaxes(categoryorder="array", categoryarray=[n for _, n, _ in noms][::-1], range=[-0.5, 2.5])
        st.plotly_chart(tl, width="stretch", key="timeline", config=PLOTLY_CONFIG, alt="Décisions B1, B2 et EVA-Guard dans le temps")


def incident_tab(records):
    incidents = [r for r in records if r.get("alerte")]
    if not incidents:
        st.info("Aucune anomalie détectée pour l'instant.")
        return
    confirmed = [r for r in incidents if r["eva"]]
    rec = confirmed[-1] if confirmed and st.toggle("Montrer la dernière attaque CONFIRMÉE", value=False, key="voir_confirmee") else incidents[-1]
    st.caption(f"Fenêtre de {heure(rec['timestamp'])} · scénario {rec['scenario']} / {rec['phase']}")

    a, b = st.columns(2)
    with a:
        st.markdown("#### 1. Alerte (agent Détection)")
        al = rec["alerte"]
        st.write(f"Score d'anomalie : **{al['score']}** ({al['methode']})")
        st.dataframe(pd.DataFrame(al["top_features"]), hide_index=True, width="stretch")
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
                                   for p in rec["preuves"]]), hide_index=True, width="stretch")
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
    st.dataframe(metrics(ep), hide_index=True, width="stretch")
    st.markdown("#### Détail des épisodes")
    st.dataframe(ep, hide_index=True, width="stretch")
    st.caption("Le but : EVA-Guard garde un Recall proche de B1, avec beaucoup moins de faux positifs (FPR). "
               "Le prix : un délai de confirmation un peu plus long.")


AIDE = """
#### La grande carte en haut : la décision
| Couleur | Sens |
|---|---|
| 🟩 **Normal** | Le ML ne voit rien de bizarre. |
| 🟨 **Anomalie — NON CONFIRMÉE** | Il y a une alerte, mais pas assez de preuves. |
| 🟥 **ATTAQUE CONFIRMÉE** | Au moins **3 preuves**, de **2 sources**, pendant **2 fenêtres** de suite. |

Une **fenêtre** = 10 secondes de mesures. L'**hypothèse** vient du LLM, ou de **règles** simples quand le LLM réfléchit encore. Elle peut être fausse : ce sont les preuves qui décident.

#### Les 6 chiffres et les 6 courbes
| Mesure | Sens | Normal |
|---|---|---|
| **Pairs** | les voisins de la victime | 5 |
| **Pairs honnêtes** | la part de voisins sûrs | 100 % |
| **Retard de sync** | les blocs qui manquent à la victime | 0 ou 1 |
| **CPU** | le travail du processeur | environ 1 % |
| **Txpool** | les transactions qui attendent | quelques-unes |
| **RPC p95** | le temps de réponse de la victime | environ 3 ms |
| **Trafic entrant** | les données reçues des voisins | quelques centaines d'octets/s |

#### « Qui crie attaque ? »
**B1** = ML seul. **B2** = ML + LLM. **EVA-Guard** = ML + LLM + preuves. Un carré = « attaque ».

#### L'onglet Incident (les 5 agents)
1. **Détection** : les mesures bizarres. `z` = l'écart avec la normale (3 ou plus = anormal).
2. **Interprétation** : l'hypothèse du LLM et sa confiance.
3. **Corrélation** : les preuves mesurées, ✅ vraie ou ❌ fausse.
4. **Confirmation** : la règle fixe décide.
5. **Restitution** : le rapport et les conseils.
"""


st.title("🛡️ EVA-Guard")
st.caption("Le LLM propose · les outils mesurent · la règle décide")


@st.fragment(run_every=5)
def live_view():
    records = read_jsonl(DECISIONS)
    if not records:
        st.warning("Aucune décision pour l'instant. Lance `.venv\\Scripts\\python agents\\run.py` (mode live).")
        return
    live = read_live()
    status_card(records[-1])
    freshness(live, records)
    t1, t2, t3 = st.tabs(["📈 En direct", "🔎 Incident", "📖 Aide"], key="onglets")
    with t1, st.container(key="zone_courbes"):
        st.html("<style>.st-key-zone_courbes{user-select:none}</style>")  # glisser la souris ne surligne pas le texte
        live_tab(live, records)
    with t2:
        incident_tab(records)
    with t3:
        st.markdown(AIDE)


live_view()
st.divider()
with st.expander("📊 Résultats : B1 vs B2 vs EVA-Guard", expanded=False):
    results_tab()
