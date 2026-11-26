"""
Évaluation complète en mode REPLAY : B1 vs B2 vs EVA-Guard + étude ablative.

Pour chaque variante, on rejoue toutes les fenêtres enregistrées dans les 5 agents,
puis on calcule les métriques par épisode (evaluation/metrics.py).

Sorties :
    evaluation/results/comparaison.csv   (une ligne par variante et par système)
    evaluation/results/comparaison.md    (le même tableau, prêt pour le rapport)

Usage : python evaluation/run_experiments.py
"""

import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "agents"), str(ROOT / "evaluation")]
os.environ.setdefault("EVA_LLM", "off")  # replay sans coût par défaut (mettre EVA_LLM=auto pour le LLM)

from common import RAW_DIR  # noqa: E402
from metrics import metrics  # noqa: E402
from run import episodes, replay  # noqa: E402

RESULTS = ROOT / "evaluation" / "results"
BASE = {"rag": True, "k": 3, "persistance": True, "sources_off": ()}

VARIANTS = {
    # détecteur de l'agent 1
    "zscore (référence)": {"detector": "zscore"},
    "isolation-forest": {"detector": "iforest"},
    # ablation (avec le z-score)
    "k = 2": {"detector": "zscore", "k": 2},
    "k = 4": {"detector": "zscore", "k": 4},
    "sans persistance": {"detector": "zscore", "persistance": False},
    "sans P2P": {"detector": "zscore", "sources_off": ("P2P",)},
    "sans CHAIN": {"detector": "zscore", "sources_off": ("CHAIN",)},
    "sans SYS": {"detector": "zscore", "sources_off": ("SYS",)},
    "sans RPC": {"detector": "zscore", "sources_off": ("RPC",)},
}


def main():
    files = sorted(RAW_DIR.glob("collect_*.csv"))
    rows = []
    for name, change in VARIANTS.items():
        print(f"Replay : {name} ...", flush=True)
        records = replay(files, {**BASE, **change})
        ep = episodes(records)
        m = metrics(ep)
        m.insert(0, "variante", name)
        m.insert(1, "épisodes", len(ep))
        rows.append(m)
    table = pd.concat(rows, ignore_index=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    table.to_csv(RESULTS / "comparaison.csv", index=False)
    (RESULTS / "comparaison.md").write_text(table.to_markdown(index=False), encoding="utf-8")
    pd.set_option("display.width", 250)
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
