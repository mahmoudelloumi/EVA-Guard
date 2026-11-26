"""
Métriques d'évaluation par ÉPISODE (un run = un épisode).

    TP : attaque réelle et décision « attaque »
    FP : run normal ou bénin, mais décision « attaque »
    FN : attaque réelle, mais pas de décision « attaque »
    TN : run normal ou bénin, et pas de décision « attaque »

    Precision = TP / (TP + FP)      Recall = TP / (TP + FN)
    F1 = 2 P R / (P + R)            FPR = FP / (FP + TN)
    Délai = temps entre le début de l'attaque et la décision (TTD pour B1, TTC pour EVA-Guard)
"""

import pandas as pd

SYSTEMS = {"b1": "B1 : ML seul", "b2": "B2 : ML + LLM/RAG", "eva": "EVA-Guard : + agents + preuves"}


def metrics(episodes: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for key, name in SYSTEMS.items():
        y, p = episodes["attaque_reelle"].astype(bool), episodes[key].astype(bool)
        tp, fp = int((y & p).sum()), int((~y & p).sum())
        fn, tn = int((y & ~p).sum()), int((~y & ~p).sum())
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        delays = episodes.loc[y & p, f"{key}_delai_s"].dropna()
        rows.append({"système": name, "TP": tp, "FP": fp, "FN": fn, "TN": tn,
                     "Precision": round(precision, 3), "Recall": round(recall, 3), "F1": round(f1, 3),
                     "FPR": round(fp / (fp + tn), 3) if fp + tn else 0.0,
                     "délai moyen (s)": round(float(delays.mean()), 1) if len(delays) else None})
    return pd.DataFrame(rows)
