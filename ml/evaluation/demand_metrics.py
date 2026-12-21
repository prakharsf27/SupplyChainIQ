"""Zero-safe demand forecasting metrics (MAE, RMSE, WAPE) and category summaries."""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_wape(y_true: np.ndarray, y_pred: np.ndarray) -> float | None:
    """Weighted Absolute Percentage Error; returns None if total actual demand is zero."""
    denom = float(np.sum(np.abs(y_true)))
    if denom == 0.0:
        return None
    return round(float(np.sum(np.abs(y_true - y_pred)) / denom), 4)


def compute_forecast_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    """Compute MAE, RMSE, WAPE, and bias safely without dividing by zero."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.maximum(0.0, np.asarray(y_pred, dtype=float))
    mae = float(np.mean(np.abs(yt - yp)))
    rmse = float(np.sqrt(np.mean((yt - yp) ** 2)))
    wape = compute_wape(yt, yp)
    bias = float(np.mean(yp - yt))
    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "wape": wape,
        "bias": round(bias, 4),
        "total_actual": round(float(yt.sum()), 2),
        "total_predicted": round(float(yp.sum()), 2),
        "n_observations": int(len(yt)),
    }


def compute_category_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Compute per-category MAE, RMSE, and WAPE from columns [category_name_en, actual, predicted]."""
    rows: list[dict] = []
    for cat, group in df.groupby("category_name_en"):
        m = compute_forecast_metrics(group["actual"].to_numpy(), group["predicted"].to_numpy())
        rows.append({"category_name_en": cat, **m})
    return pd.DataFrame(rows).sort_values("total_actual", ascending=False).reset_index(drop=True)
