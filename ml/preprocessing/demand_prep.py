"""Preprocessing and feature building for weekly category demand forecasting."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ml.configs.ml_config import DEMAND_LAST_COMPLETE_WEEK

DEMAND_NUMERIC_FEATURES = [
    "lag_1w",
    "lag_2w",
    "lag_4w",
    "lag_8w",
    "roll_mean_4w",
    "roll_std_4w",
    "roll_mean_8w",
    "month",
    "quarter",
    "week_of_year",
    "week_sin",
    "week_cos",
]

DEMAND_CATEGORICAL_FEATURES = ["category_name_en"]
DEMAND_MODEL_FEATURES = DEMAND_NUMERIC_FEATURES + DEMAND_CATEGORICAL_FEATURES
TARGET_COL = "item_quantity"


def load_complete_demand_panel(
    df: pd.DataFrame,
    last_complete_week: str = DEMAND_LAST_COMPLETE_WEEK,
) -> tuple[pd.DataFrame, dict]:
    """Ensure datetime typing, chronological order, and truncate partial trailing weeks."""
    panel = df.copy()
    panel["week_dt"] = pd.to_datetime(panel["week_start_date"])
    cutoff = pd.Timestamp(last_complete_week)
    dropped_rows = int((panel["week_dt"] > cutoff).sum())
    dropped_weeks = sorted(panel.loc[panel["week_dt"] > cutoff, "week_dt"].dt.strftime("%Y-%m-%d").unique())

    panel = panel.loc[panel["week_dt"] <= cutoff].sort_values(
        ["category_name_en", "week_dt"]
    ).reset_index(drop=True)

    meta = {
        "last_complete_week": last_complete_week,
        "dropped_partial_rows": dropped_rows,
        "dropped_partial_weeks": dropped_weeks,
        "retained_rows": int(len(panel)),
        "categories": int(panel["category_name_en"].nunique()),
        "weeks": int(panel["week_dt"].nunique()),
    }
    return panel, meta


def recompute_lag_features_from_history(panel: pd.DataFrame) -> pd.DataFrame:
    """Recompute strictly backward-looking lags, rolling stats, and calendar features."""
    df = panel.sort_values(["category_name_en", "week_dt"]).reset_index(drop=True).copy()
    grp = df.groupby("category_name_en")[TARGET_COL]

    for lag in (1, 2, 4, 8):
        df[f"lag_{lag}w"] = grp.shift(lag)

    shifted = grp.shift(1)
    df["roll_mean_4w"] = shifted.groupby(df["category_name_en"]).transform(
        lambda s: s.rolling(4, min_periods=1).mean()
    )
    df["roll_std_4w"] = shifted.groupby(df["category_name_en"]).transform(
        lambda s: s.rolling(4, min_periods=2).std()
    )
    df["roll_mean_8w"] = shifted.groupby(df["category_name_en"]).transform(
        lambda s: s.rolling(8, min_periods=1).mean()
    )

    iso = df["week_dt"].dt.isocalendar()
    df["year"] = df["week_dt"].dt.year.astype(int)
    df["month"] = df["week_dt"].dt.month.astype(int)
    df["quarter"] = df["week_dt"].dt.quarter.astype(int)
    df["week_of_year"] = iso["week"].astype(int)
    df["week_sin"] = np.sin(2.0 * np.pi * df["week_of_year"] / 52.0)
    df["week_cos"] = np.cos(2.0 * np.pi * df["week_of_year"] / 52.0)
    return df


def build_rolling_origin_cutoffs(
    weeks: pd.Series,
    n_folds: int = 3,
    horizon_weeks: int = 4,
) -> list[pd.Timestamp]:
    """Return chronological forecast origin weeks (last known train week per fold)."""
    unique_weeks = sorted(pd.to_datetime(weeks).unique())
    if len(unique_weeks) < horizon_weeks * (n_folds + 2):
        raise ValueError("Not enough weeks for requested rolling-origin backtest configuration.")
    cutoffs: list[pd.Timestamp] = []
    for k in range(n_folds, 0, -1):
        idx = len(unique_weeks) - 1 - k * horizon_weeks
        cutoffs.append(pd.Timestamp(unique_weeks[idx]))
    return cutoffs
