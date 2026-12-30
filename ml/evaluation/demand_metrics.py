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


def compute_backtest_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    lower_80: np.ndarray | None = None,
    upper_80: np.ndarray | None = None,
    baseline_pred: np.ndarray | None = None,
) -> dict:
    """Compute comprehensive, zero-safe evaluation metrics for a backtest window.

    MAPE strictly excludes zero-demand observations (y_true == 0) to prevent division
    by zero and reports how many zero-demand points were excluded.
    The normalized score ``100 * (1 - WAPE)`` is a derived score, not statistical accuracy.
    """
    yt = np.asarray(y_true, dtype=float)
    yp = np.maximum(0.0, np.asarray(y_pred, dtype=float))
    n = int(len(yt))
    if n == 0:
        return {
            "n_observations": 0,
            "n_zero_actuals": 0,
            "total_actual": 0.0,
            "total_predicted": 0.0,
            "mae": None,
            "rmse": None,
            "wape": None,
            "mape": None,
            "mape_n_nonzero": 0,
            "mape_excluded_zeros": 0,
            "bias": None,
            "normalized_score": None,
            "coverage_80": None,
            "baseline_wape": None,
            "wape_improvement_vs_baseline": None,
        }

    abs_err = np.abs(yt - yp)
    mae = float(np.mean(abs_err))
    rmse = float(np.sqrt(np.mean((yt - yp) ** 2)))
    wape = compute_wape(yt, yp)
    bias = float(np.mean(yp - yt))

    nonzero_mask = yt > 0.0
    n_zero = int(np.sum(~nonzero_mask))
    n_nonzero = int(np.sum(nonzero_mask))
    mape: float | None = None
    if n_nonzero > 0:
        mape = round(float(np.mean(np.abs(yt[nonzero_mask] - yp[nonzero_mask]) / yt[nonzero_mask])), 4)

    normalized_score = round(100.0 * (1.0 - wape), 2) if wape is not None else None

    coverage_80: float | None = None
    if lower_80 is not None and upper_80 is not None:
        lo = np.asarray(lower_80, dtype=float)
        hi = np.asarray(upper_80, dtype=float)
        coverage_80 = round(float(np.mean((yt >= lo) & (yt <= hi))), 4)

    baseline_wape: float | None = None
    improvement: float | None = None
    if baseline_pred is not None:
        bp = np.maximum(0.0, np.asarray(baseline_pred, dtype=float))
        baseline_wape = compute_wape(yt, bp)
        if baseline_wape is not None and wape is not None:
            improvement = round(baseline_wape - wape, 4)

    return {
        "n_observations": n,
        "n_zero_actuals": n_zero,
        "total_actual": round(float(yt.sum()), 2),
        "total_predicted": round(float(yp.sum()), 2),
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "wape": wape,
        "mape": mape,
        "mape_n_nonzero": n_nonzero,
        "mape_excluded_zeros": n_zero,
        "bias": round(bias, 4),
        "normalized_score": normalized_score,
        "coverage_80": coverage_80,
        "baseline_wape": baseline_wape,
        "wape_improvement_vs_baseline": improvement,
    }
