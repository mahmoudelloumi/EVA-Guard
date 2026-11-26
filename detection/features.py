"""
Construction du DATASET pour le ML.

Une ligne = une fenêtre de 10 s.
  - X      : les features surveillées (les mêmes que l'agent Détection)
  - label  : normal / eclipse / dos_p2p / rpc_flood   (vient du collecteur : phase « active » d'une attaque)
  - groupe : le run (épisode). Les fenêtres « libres » (hors expérience) sont groupées par blocs de 5 min.
             -> le split train/test se fait PAR GROUPE, jamais fenêtre par fenêtre (pas de fuite de données).

On enlève : les fenêtres de remise en état du labo (« preparation ») et les runs écartés (data/runs_exclus.csv).
"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agents"))
from common import load_raw  # noqa: E402
from detection import WATCHED  # noqa: E402

FEATURES = WATCHED


def build_dataset() -> pd.DataFrame:
    df = load_raw()
    excluded_file = ROOT / "data" / "runs_exclus.csv"
    excluded = set(pd.read_csv(excluded_file)["run_id"]) if excluded_file.exists() else set()
    df = df[~df["scenario"].eq("preparation") & ~df["run_id"].isin(excluded)].copy()
    df = df[df["victim_up"].eq(1)]  # les fenêtres sans mesure ne servent pas à l'apprentissage
    df[FEATURES] = df[FEATURES].apply(pd.to_numeric, errors="coerce").fillna(0.0)

    libre = df["run_id"].eq("libre")
    df["groupe"] = df["run_id"]
    df.loc[libre, "groupe"] = "libre_" + (df.loc[libre, "ts"] // 300).astype(int).astype(str)
    # « normal » au sens large : hors expérience, ou phase pre d'une expérience
    df["fenetre_normale"] = df["scenario"].eq("normal") | df["phase"].eq("pre")
    return df.reset_index(drop=True)


if __name__ == "__main__":
    d = build_dataset()
    print(f"{len(d)} fenêtres, {d['groupe'].nunique()} groupes")
    print(d["label"].value_counts().to_string())
