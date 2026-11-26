"""
Entraînement des modèles ML de détection (Baseline 1).

1. Isolation Forest (NON supervisé) : appris SEULEMENT sur les fenêtres normales.
   Il donne un score d'anomalie. Seuil = 99e percentile des scores normaux d'entraînement.
   -> bien pour détecter des choses jamais vues.
2. XGBoost et Random Forest (SUPERVISÉS) : apprennent la classe (normal / eclipse / dos_p2p ...).

Validation : GroupKFold PAR RUN (un run entier est soit en train, soit en test).
Sinon, des fenêtres voisines du même run seraient dans train ET test : fuite de données,
résultats trop beaux et faux.

Sorties :
    detection/models/iforest.joblib   (utilisé par l'agent Détection)
    detection/models/xgboost.joblib
    evaluation/results/ml_resultats.json

Usage : python detection/train.py
"""

import json
import sys
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBClassifier

sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import FEATURES, ROOT, build_dataset  # noqa: E402

MODELS_DIR = ROOT / "detection" / "models"
RESULTS_FILE = ROOT / "evaluation" / "results" / "ml_resultats.json"
PERCENTILE = 99
N_SPLITS = 5
SEED = 42


def iforest_fit(X_normal):
    model = IsolationForest(n_estimators=300, random_state=SEED).fit(X_normal)
    scores = -model.score_samples(X_normal)  # plus grand = plus anormal
    return model, float(np.percentile(scores, PERCENTILE))


def evaluate_iforest(df):
    """Validation croisée par run : on apprend le normal sur les runs de train, on teste sur les autres."""
    X, y_true = df[FEATURES].values, (df["label"] != "normal").values
    pred = np.zeros(len(df), dtype=bool)
    for train, test in GroupKFold(N_SPLITS).split(X, groups=df["groupe"]):
        normal_train = train[df["fenetre_normale"].values[train] & ~y_true[train]]
        model, threshold = iforest_fit(X[normal_train])
        pred[test] = -model.score_samples(X[test]) >= threshold
    benign = df["scenario"].str.startswith("benign").values & ~y_true
    return {
        "precision": round(precision_score(y_true, pred), 3),
        "recall": round(recall_score(y_true, pred), 3),
        "f1": round(f1_score(y_true, pred), 3),
        "taux_alerte_fenetres_normales": round(float(pred[df["fenetre_normale"].values & ~y_true].mean()), 3),
        "taux_alerte_fenetres_benignes": round(float(pred[benign].mean()), 3) if benign.any() else None,
    }


def evaluate_supervised(df, make_model, name):
    X = df[FEATURES].values
    enc = LabelEncoder().fit(df["label"])
    y = enc.transform(df["label"])
    pred = np.zeros(len(df), dtype=int)
    for train, test in GroupKFold(N_SPLITS).split(X, groups=df["groupe"]):
        model = make_model(len(enc.classes_))
        model.fit(X[train], y[train])
        pred[test] = model.predict(X[test])
    labels = list(enc.classes_)
    print(f"\n--- {name} (validation croisée par run) ---")
    print(classification_report(y, pred, target_names=labels, zero_division=0))
    return {
        "f1_macro": round(f1_score(y, pred, average="macro"), 3),
        "classes": labels,
        "matrice_confusion": confusion_matrix(y, pred).tolist(),
    }


def make_xgb(n_classes):
    return XGBClassifier(n_estimators=200, max_depth=4, learning_rate=0.1, random_state=SEED,
                         objective="multi:softprob" if n_classes > 2 else "binary:logistic")


def make_rf(_):
    return RandomForestClassifier(n_estimators=300, class_weight="balanced", random_state=SEED)


def main():
    df = build_dataset()
    print(f"Dataset : {len(df)} fenêtres, {df['groupe'].nunique()} runs/groupes")
    print(df["label"].value_counts().to_string())

    results = {"n_fenetres": len(df), "n_groupes": int(df["groupe"].nunique()), "features": FEATURES,
               "isolation_forest": evaluate_iforest(df)}
    print("\n--- Isolation Forest (validation croisée par run) ---")
    print(json.dumps(results["isolation_forest"], indent=2))
    results["xgboost"] = evaluate_supervised(df, make_xgb, "XGBoost")
    results["random_forest"] = evaluate_supervised(df, make_rf, "Random Forest")

    # Modèles finaux, appris sur toutes les données
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    normal = df[df["fenetre_normale"] & df["label"].eq("normal")]
    model, threshold = iforest_fit(normal[FEATURES].values)
    joblib.dump({"model": model, "features": FEATURES, "threshold": threshold}, MODELS_DIR / "iforest.joblib")
    enc = LabelEncoder().fit(df["label"])
    xgb = make_xgb(len(enc.classes_)).fit(df[FEATURES].values, enc.transform(df["label"]))
    joblib.dump({"model": xgb, "features": FEATURES, "classes": list(enc.classes_)}, MODELS_DIR / "xgboost.joblib")

    RESULTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_FILE.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nModèles -> {MODELS_DIR.relative_to(ROOT)}   Résultats -> {RESULTS_FILE.relative_to(ROOT)}")
    print(f"Seuil Isolation Forest (percentile {PERCENTILE} du normal) : {threshold:.4f}")


if __name__ == "__main__":
    main()
