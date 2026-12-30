"""Reproducible offline historical backtesting script for weekly category demand forecasting.

Strictly prevents future-data leakage:
- Incomplete trailing Olist weeks (after ``DEMAND_LAST_COMPLETE_WEEK`` = 2018-08-20) are
  excluded before splitting, training, and evaluation.
- For each historical cutoff week ``T``:
  * Only rows with ``week_dt <= T`` are used to fit preprocessing, train XGBoost, compute
    inner pre-cutoff validation residuals for 80% prediction intervals, and generate the
    naive baseline.
  * Predictions are generated recursively up to ``min(13 weeks, last_complete_week)``.
  * Evaluation is never performed beyond available complete actual observations.

Outputs compact serving artifacts under ``ml/artifacts/demand/`` so FastAPI serves
backtest evaluations immediately without expensive retraining on Render free tier.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ml.configs.ml_config import (
    DEMAND_ARTIFACTS_DIR,
    DEMAND_DATASET_PATH,
    DEMAND_LAST_COMPLETE_WEEK,
    FORECAST_HORIZONS_WEEKS,
)
from ml.evaluation.demand_metrics import compute_backtest_metrics
from ml.preprocessing.demand_prep import (
    DEMAND_MODEL_FEATURES,
    TARGET_COL,
    load_complete_demand_panel,
    recompute_lag_features_from_history,
)
from ml.training.train_demand import (
    _baseline_forecast,
    _build_demand_preprocessor,
    _make_ml_model,
    _recursive_forecast_ml,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("supplychainiq.ml.demand_backtest")

# Complete historical cutoffs aligned to Monday week_start_date in Olist (2016-08-29..2018-08-20).
# Every cutoff guarantees at least 1 complete evaluation week after cutoff.
DEFAULT_CUTOFFS: tuple[str, ...] = (
    "2017-10-23",  # Spans Black Friday 2017 (nov peak) — tests novel seasonality
    "2018-01-29",  # Full 1w, 4w, 13w post-cutoff evaluation
    "2018-03-26",  # Full 1w, 4w, 13w post-cutoff evaluation
    "2018-05-21",  # Full 1w, 4w, 13w evaluation ending on 2018-08-20
    "2018-06-25",  # Full 1w, 4w evaluation (max 8w available)
    "2018-07-23",  # Full 1w, 4w evaluation ending on 2018-08-20
    "2018-08-13",  # 1w evaluation on 2018-08-20
)

MAX_HORIZON_WEEKS = max(FORECAST_HORIZONS_WEEKS.values())  # 13
INNER_INTERVAL_HORIZON = 4


def _fit_xgb_on_history(history_df: pd.DataFrame) -> tuple[Any, Any]:
    """Fit preprocessor and XGBoost strictly on ``history_df`` (<= cutoff)."""
    feat_df = recompute_lag_features_from_history(history_df)
    preprocessor = _build_demand_preprocessor()
    X_train = preprocessor.fit_transform(feat_df[DEMAND_MODEL_FEATURES])
    y_train = feat_df[TARGET_COL].to_numpy(dtype=float)
    model, _ = _make_ml_model("xgboost")
    model.fit(X_train, y_train)
    return model, preprocessor


def _estimate_pre_cutoff_quantiles(history_df: pd.DataFrame) -> dict[int, tuple[float, float]]:
    """Estimate empirical 80% (q10, q90) residual quantiles strictly from pre-cutoff history."""
    unique_weeks = sorted(history_df["week_dt"].unique())
    inner_cutoff_idx = len(unique_weeks) - 1 - INNER_INTERVAL_HORIZON
    if inner_cutoff_idx < 12:
        return {step: (-5.0 * np.sqrt(step), 5.0 * np.sqrt(step)) for step in range(1, MAX_HORIZON_WEEKS + 1)}

    inner_cutoff = unique_weeks[inner_cutoff_idx]
    inner_train = history_df.loc[history_df["week_dt"] <= inner_cutoff].copy()
    inner_val = history_df.loc[history_df["week_dt"] > inner_cutoff].copy()

    inner_model, inner_prep = _fit_xgb_on_history(inner_train)
    inner_preds = _recursive_forecast_ml(inner_model, inner_prep, inner_train, INNER_INTERVAL_HORIZON)
    merged = inner_preds.merge(
        inner_val[["category_name_en", "week_dt", TARGET_COL]].rename(columns={TARGET_COL: "actual"}),
        on=["category_name_en", "week_dt"],
        how="inner",
    )
    if merged.empty:
        return {step: (-5.0 * np.sqrt(step), 5.0 * np.sqrt(step)) for step in range(1, MAX_HORIZON_WEEKS + 1)}

    merged["residual"] = merged["actual"] - merged["predicted"]
    step_quantiles: dict[int, tuple[float, float]] = {}
    for step in range(1, INNER_INTERVAL_HORIZON + 1):
        sub = merged.loc[merged["horizon_step"] == step, "residual"]
        if len(sub) >= 10:
            step_quantiles[step] = (float(np.quantile(sub, 0.10)), float(np.quantile(sub, 0.90)))
        else:
            step_quantiles[step] = (
                float(np.quantile(merged["residual"], 0.10)),
                float(np.quantile(merged["residual"], 0.90)),
            )

    base_q10, base_q90 = step_quantiles[INNER_INTERVAL_HORIZON]
    for step in range(INNER_INTERVAL_HORIZON + 1, MAX_HORIZON_WEEKS + 1):
        scale = float(np.sqrt(step / INNER_INTERVAL_HORIZON))
        step_quantiles[step] = (base_q10 * scale, base_q90 * scale)
    return step_quantiles


def run_backtest_for_cutoff(
    panel: pd.DataFrame,
    cutoff_str: str,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run leak-free XGBoost + naive baseline backtest for a single complete cutoff week."""
    cutoff_dt = pd.Timestamp(cutoff_str)
    all_weeks = sorted(panel["week_dt"].unique())
    if cutoff_dt not in all_weeks:
        raise ValueError(f"Cutoff {cutoff_str} is not an available complete week in panel.")

    future_weeks = [w for w in all_weeks if w > cutoff_dt]
    if not future_weeks:
        raise ValueError(f"No complete evaluation weeks exist after cutoff {cutoff_str}.")

    max_eval_weeks = min(MAX_HORIZON_WEEKS, len(future_weeks))
    train_df = panel.loc[panel["week_dt"] <= cutoff_dt].copy()
    eval_df = panel.loc[panel["week_dt"] > cutoff_dt].copy()

    # Assert strict chronological boundary (zero leakage)
    assert train_df["week_dt"].max() <= cutoff_dt
    assert eval_df["week_dt"].min() > cutoff_dt

    logger.info(
        "Cutoff %s | train_rows=%d (<= %s) | eval_weeks_available=%d (running %d)",
        cutoff_str,
        len(train_df),
        train_df["week_dt"].max().strftime("%Y-%m-%d"),
        len(future_weeks),
        max_eval_weeks,
    )

    # Estimate intervals strictly from pre-cutoff history
    step_q = _estimate_pre_cutoff_quantiles(train_df)

    # Fit preprocessor + XGBoost strictly on train_df
    model, preprocessor = _fit_xgb_on_history(train_df)
    xgb_preds = _recursive_forecast_ml(model, preprocessor, train_df, max_eval_weeks)
    naive_preds = _baseline_forecast("naive", train_df, max_eval_weeks).rename(
        columns={"predicted": "baseline_predicted"}
    )

    out = (
        xgb_preds.merge(
            naive_preds[["category_name_en", "week_dt", "baseline_predicted"]],
            on=["category_name_en", "week_dt"],
            how="left",
        )
        .merge(
            eval_df[["category_name_en", "week_dt", TARGET_COL]].rename(columns={TARGET_COL: "actual"}),
            on=["category_name_en", "week_dt"],
            how="inner",
        )
        .sort_values(["category_name_en", "horizon_step"])
        .reset_index(drop=True)
    )

    lows: list[float] = []
    highs: list[float] = []
    for _, row in out.iterrows():
        q10, q90 = step_q[int(row["horizon_step"])]
        pred = float(row["predicted"])
        lows.append(round(max(0.0, pred + q10), 2))
        highs.append(round(max(0.0, pred + q90), 2))

    out["cutoff_date"] = cutoff_str
    out["week_start_date"] = out["week_dt"].dt.strftime("%Y-%m-%d")
    out["lower_80"] = lows
    out["upper_80"] = highs
    out = out[
        [
            "cutoff_date",
            "category_name_en",
            "week_start_date",
            "horizon_step",
            "actual",
            "predicted",
            "baseline_predicted",
            "lower_80",
            "upper_80",
        ]
    ]

    supported_horizons = [
        h for h, weeks in FORECAST_HORIZONS_WEEKS.items() if weeks <= max_eval_weeks
    ]
    cutoff_meta = {
        "cutoff_date": cutoff_str,
        "train_rows": int(len(train_df)),
        "train_weeks": int(train_df["week_dt"].nunique()),
        "max_eval_weeks": int(max_eval_weeks),
        "supported_horizons": supported_horizons,
        "eval_end_date": str(out["week_start_date"].max()),
        "metrics_4w_or_max": compute_backtest_metrics(
            out.loc[out["horizon_step"] <= min(4, max_eval_weeks), "actual"].to_numpy(),
            out.loc[out["horizon_step"] <= min(4, max_eval_weeks), "predicted"].to_numpy(),
            out.loc[out["horizon_step"] <= min(4, max_eval_weeks), "lower_80"].to_numpy(),
            out.loc[out["horizon_step"] <= min(4, max_eval_weeks), "upper_80"].to_numpy(),
            out.loc[out["horizon_step"] <= min(4, max_eval_weeks), "baseline_predicted"].to_numpy(),
        ),
    }
    return out, cutoff_meta


def generate_backtest_artifacts(
    dataset_path: Path = DEMAND_DATASET_PATH,
    output_dir: Path = DEMAND_ARTIFACTS_DIR,
    cutoffs: tuple[str, ...] = DEFAULT_CUTOFFS,
) -> dict[str, Any]:
    """Run offline backtesting across complete cutoffs and persist compact serving artifacts."""
    raw = pd.read_parquet(dataset_path)
    panel, panel_meta = load_complete_demand_panel(raw, last_complete_week=DEMAND_LAST_COMPLETE_WEEK)

    all_results: list[pd.DataFrame] = []
    cutoff_summaries: list[dict[str, Any]] = []
    for c in cutoffs:
        res_df, meta = run_backtest_for_cutoff(panel, c)
        all_results.append(res_df)
        cutoff_summaries.append(meta)

    results_df = pd.concat(all_results, ignore_index=True)

    # Persist compact complete weekly category history (through 2018-08-20) so Render
    # can serve pre-cutoff training demand without loading raw Gold files.
    history_df = panel[["category_name_en", "week_dt", TARGET_COL]].copy()
    history_df["week_start_date"] = history_df["week_dt"].dt.strftime("%Y-%m-%d")
    history_df = history_df[["category_name_en", "week_start_date", TARGET_COL]].rename(
        columns={TARGET_COL: "item_quantity"}
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    results_path = output_dir / "backtest_results.parquet"
    history_path = output_dir / "backtest_history.parquet"
    meta_path = output_dir / "backtest_metadata.json"

    results_df.to_parquet(results_path, index=False)
    history_df.to_parquet(history_path, index=False)

    # Overall pooled backtest summary across evaluated windows
    overall_metrics = compute_backtest_metrics(
        results_df["actual"].to_numpy(),
        results_df["predicted"].to_numpy(),
        results_df["lower_80"].to_numpy(),
        results_df["upper_80"].to_numpy(),
        results_df["baseline_predicted"].to_numpy(),
    )

    # Reference global metrics from Phase 3 train_demand.py if present
    champion_metrics_path = output_dir / "metrics.json"
    champion_ref = None
    if champion_metrics_path.is_file():
        m = json.loads(champion_metrics_path.read_text(encoding="utf-8"))
        models_list = m.get("models", [])
        xgb_entry = next(
            (item for item in models_list if isinstance(item, dict) and item.get("model_name") == "xgboost"),
            None,
        )
        naive_entry = next(
            (item for item in models_list if isinstance(item, dict) and item.get("model_name") == "naive"),
            None,
        )
        champion_ref = {
            "champion_model": m.get("champion_model", "xgboost"),
            "overall_backtest_4w": xgb_entry.get("overall") if xgb_entry else None,
            "naive_backtest_4w": naive_entry.get("overall") if naive_entry else None,
        }

    metadata: dict[str, Any] = {
        "generated_at": datetime.now(UTC).isoformat(),
        "model_name": "xgboost",
        "baseline_name": "naive_last_week",
        "dataset_span": {
            "first_complete_week": str(panel["week_dt"].min().strftime("%Y-%m-%d")),
            "last_complete_week": DEMAND_LAST_COMPLETE_WEEK,
            "excluded_incomplete_weeks": panel_meta["dropped_partial_weeks"],
            "excluded_incomplete_rows": panel_meta["dropped_partial_rows"],
            "categories": panel_meta["categories"],
            "complete_weeks": panel_meta["weeks"],
            "zero_demand_handling": (
                "Observed zero-demand category-weeks within complete weeks (<= 2018-08-20) "
                "are retained as genuine zeros. Trailing incomplete weeks after 2018-08-20 "
                "are excluded from both training and evaluation."
            ),
        },
        "horizon_mapping": FORECAST_HORIZONS_WEEKS,
        "cutoffs": cutoff_summaries,
        "pooled_backtest_metrics": overall_metrics,
        "champion_reference": champion_ref,
        "artifacts": {
            "results_rows": int(len(results_df)),
            "history_rows": int(len(history_df)),
        },
        "seasonality_note": (
            "The Olist dataset contains only one Black Friday peak (week 2017-11-20, 3,490 units). "
            "Tree models trained with calendar features learn a sharp seasonal spike for "
            "week_of_year 47 (~mid-November 2018), whereas pre-November 2017 cutoffs cannot "
            "anticipate that unseen event."
        ),
    }
    meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    logger.info(
        "Saved backtest artifacts: %s (%d rows), %s (%d rows), %s",
        results_path,
        len(results_df),
        history_path,
        len(history_df),
        meta_path,
    )
    return metadata


if __name__ == "__main__":
    meta = generate_backtest_artifacts()
    print(json.dumps(meta["pooled_backtest_metrics"], indent=2))
