"""Evaluation metrics and operational threshold tuning for delivery delay classification."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def compute_classification_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    threshold: float = 0.5,
) -> dict:
    """Compute full imbalanced classification metrics at a given probability threshold."""
    y_pred = (y_prob >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return {
        "threshold": round(float(threshold), 4),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
        "confusion_matrix": {
            "tn": int(tn),
            "fp": int(fp),
            "fn": int(fn),
            "tp": int(tp),
        },
        "predicted_positive_rate": round(float(y_pred.mean()), 4),
    }


def analyze_thresholds(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    thresholds: list[float] | None = None,
) -> tuple[list[dict], dict]:
    """Sweep probability thresholds on validation data and select optimal F1 threshold."""
    grid = thresholds or [round(t, 2) for t in np.arange(0.10, 0.91, 0.05)]
    curve: list[dict] = []
    for t in grid:
        m = compute_classification_metrics(y_true, y_prob, threshold=t)
        curve.append(
            {
                "threshold": m["threshold"],
                "precision": m["precision"],
                "recall": m["recall"],
                "f1": m["f1"],
                "predicted_positive_rate": m["predicted_positive_rate"],
            }
        )
    best = max(curve, key=lambda row: (row["f1"], row["recall"]))
    return curve, best


def assign_risk_bucket(
    probability: float,
    medium_threshold: float,
    high_threshold: float | None = None,
) -> str:
    """Map delay probability to Low / Medium / High operational risk band."""
    hi = high_threshold if high_threshold is not None else min(0.85, max(medium_threshold + 0.20, 0.65))
    if probability >= hi:
        return "High"
    if probability >= medium_threshold:
        return "Medium"
    return "Low"
