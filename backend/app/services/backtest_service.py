"""Read-only serving layer for precomputed, leak-free demand backtesting artifacts."""

from __future__ import annotations

import json
import logging
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.core.config import ROOT_DIR, get_settings

logger = logging.getLogger("supplychainiq.backtest")

HORIZON_WEEKS: dict[str, int] = {"7d": 1, "30d": 4, "90d": 13}


def _ensure_root_on_path() -> None:
    if str(ROOT_DIR) not in sys.path:
        sys.path.insert(0, str(ROOT_DIR))


class DemandBacktestService:
    """Loads compact persisted backtest artifacts once and computes slice metrics on demand."""

    def __init__(self, artifacts_dir: Path | None = None) -> None:
        base = artifacts_dir or (get_settings().ml_artifacts_path / "demand")
        self.artifacts_dir = Path(base)
        meta_path = self.artifacts_dir / "backtest_metadata.json"
        results_path = self.artifacts_dir / "backtest_results.parquet"
        history_path = self.artifacts_dir / "backtest_history.parquet"

        if not (meta_path.is_file() and results_path.is_file() and history_path.is_file()):
            logger.error("Demand backtest artifacts missing under %s", self.artifacts_dir)
            raise FileNotFoundError(
                "Demand backtesting data is temporarily unavailable. Please try again later."
            )

        self.metadata: dict[str, Any] = json.loads(meta_path.read_text(encoding="utf-8"))
        self.results: pd.DataFrame = pd.read_parquet(results_path)
        self.history: pd.DataFrame = pd.read_parquet(history_path)
        self.categories: list[str] = sorted(self.results["category_name_en"].unique().tolist())
        self.cutoff_map: dict[str, dict[str, Any]] = {
            c["cutoff_date"]: c for c in self.metadata.get("cutoffs", [])
        }

    def get_options(self) -> dict[str, Any]:
        return {
            "categories": self.categories,
            "horizons": [
                {"value": "7d", "label": "7 days (1 week)", "weeks": 1},
                {"value": "30d", "label": "30 days (4 weeks)", "weeks": 4},
                {"value": "90d", "label": "90 days (13 weeks)", "weeks": 13},
            ],
            "cutoffs": [
                {
                    "cutoff_date": c["cutoff_date"],
                    "train_weeks": c["train_weeks"],
                    "max_eval_weeks": c["max_eval_weeks"],
                    "supported_horizons": c["supported_horizons"],
                    "eval_end_date": c["eval_end_date"],
                }
                for c in self.metadata.get("cutoffs", [])
            ],
            "dataset_span": self.metadata["dataset_span"],
            "pooled_backtest_metrics": self.metadata.get("pooled_backtest_metrics"),
            "champion_reference": self.metadata.get("champion_reference"),
            "seasonality_note": self.metadata.get("seasonality_note", ""),
            "model_name": self.metadata.get("model_name", "xgboost"),
            "baseline_name": self.metadata.get("baseline_name", "naive_last_week"),
        }

    def evaluate(
        self,
        cutoff_date: str,
        horizon: str = "30d",
        category: str | None = None,
        eval_weeks: int | None = None,
        train_lookback_weeks: int = 12,
    ) -> dict[str, Any]:
        _ensure_root_on_path()
        from ml.evaluation.demand_metrics import compute_backtest_metrics

        if cutoff_date not in self.cutoff_map:
            avail = sorted(self.cutoff_map.keys())
            raise ValueError(
                f"Invalid cutoff_date '{cutoff_date}'. Available cutoffs: {avail}"
            )
        if horizon not in HORIZON_WEEKS:
            raise ValueError(f"Unsupported horizon '{horizon}'. Choose from {list(HORIZON_WEEKS)}.")

        cutoff_info = self.cutoff_map[cutoff_date]
        max_available_weeks = int(cutoff_info["max_eval_weeks"])
        requested_horizon_weeks = HORIZON_WEEKS[horizon]
        if requested_horizon_weeks > max_available_weeks:
            raise ValueError(
                f"Horizon '{horizon}' ({requested_horizon_weeks} weeks) exceeds available "
                f"complete actual data after {cutoff_date} (max {max_available_weeks} weeks "
                f"through {self.metadata['dataset_span']['last_complete_week']})."
            )

        effective_eval_weeks = requested_horizon_weeks if eval_weeks is None else int(eval_weeks)
        if effective_eval_weeks < 1 or effective_eval_weeks > requested_horizon_weeks:
            raise ValueError(
                f"eval_weeks must be between 1 and {requested_horizon_weeks} "
                f"for horizon '{horizon}'."
            )

        clean_category = category.strip().lower() if category and category.strip() else None
        if clean_category and clean_category not in self.categories:
            raise ValueError(f"Unknown category '{clean_category}'.")

        eval_df = self.results.loc[
            (self.results["cutoff_date"] == cutoff_date)
            & (self.results["horizon_step"] <= effective_eval_weeks)
        ].copy()
        hist_df = self.history.loc[self.history["week_start_date"] <= cutoff_date].copy()

        if clean_category:
            eval_df = eval_df.loc[eval_df["category_name_en"] == clean_category]
            hist_df = hist_df.loc[hist_df["category_name_en"] == clean_category]
            metric_scope = f"category:{clean_category}"
        else:
            metric_scope = "all_categories_panel"

        # Evaluation metrics computed on the selected category-week observations (never hardcoded).
        metrics = compute_backtest_metrics(
            eval_df["actual"].to_numpy(dtype=float),
            eval_df["predicted"].to_numpy(dtype=float),
            eval_df["lower_80"].to_numpy(dtype=float),
            eval_df["upper_80"].to_numpy(dtype=float),
            eval_df["baseline_predicted"].to_numpy(dtype=float),
        )

        # Build aggregate weekly time series for visualization (training history + eval window).
        hist_agg = (
            hist_df.groupby("week_start_date", as_index=False)["item_quantity"]
            .sum()
            .sort_values("week_start_date")
            .tail(train_lookback_weeks)
        )
        eval_agg = (
            eval_df.groupby(["horizon_step", "week_start_date"], as_index=False)[
                ["actual", "predicted", "baseline_predicted", "lower_80", "upper_80"]
            ]
            .sum()
            .sort_values("week_start_date")
        )

        series: list[dict[str, Any]] = []
        for row in hist_agg.to_dict(orient="records"):
            series.append(
                {
                    "week_start_date": str(row["week_start_date"]),
                    "segment": "train",
                    "horizon_step": None,
                    "actual": round(float(row["item_quantity"]), 2),
                    "predicted": None,
                    "baseline_predicted": None,
                    "lower_80": None,
                    "upper_80": None,
                    "error": None,
                    "abs_error": None,
                    "in_interval_80": None,
                }
            )

        for row in eval_agg.to_dict(orient="records"):
            actual = round(float(row["actual"]), 2)
            pred = round(float(row["predicted"]), 2)
            base = round(float(row["baseline_predicted"]), 2)
            lo = round(max(0.0, float(row["lower_80"])), 2)
            hi = round(max(lo, float(row["upper_80"])), 2)
            err = round(pred - actual, 2)
            abs_err = round(float(np.abs(pred - actual)), 2)
            series.append(
                {
                    "week_start_date": str(row["week_start_date"]),
                    "segment": "eval",
                    "horizon_step": int(row["horizon_step"]),
                    "actual": actual,
                    "predicted": pred,
                    "baseline_predicted": base,
                    "lower_80": lo,
                    "upper_80": hi,
                    "error": err,
                    "abs_error": abs_err,
                    "in_interval_80": bool(lo <= actual <= hi),
                }
            )

        # Also provide aggregated weekly metrics separately when viewing all categories so
        # users can distinguish panel-level error from total-volume weekly error.
        aggregate_weekly_metrics = None
        if not clean_category and not eval_agg.empty:
            aggregate_weekly_metrics = compute_backtest_metrics(
                eval_agg["actual"].to_numpy(dtype=float),
                eval_agg["predicted"].to_numpy(dtype=float),
                eval_agg["lower_80"].to_numpy(dtype=float),
                eval_agg["upper_80"].to_numpy(dtype=float),
                eval_agg["baseline_predicted"].to_numpy(dtype=float),
            )

        return {
            "cutoff_date": cutoff_date,
            "horizon_label": horizon,
            "horizon_weeks": requested_horizon_weeks,
            "eval_weeks": effective_eval_weeks,
            "category": clean_category,
            "metric_scope": metric_scope,
            "model_name": self.metadata.get("model_name", "xgboost"),
            "baseline_name": self.metadata.get("baseline_name", "naive_last_week"),
            "dataset_span": self.metadata["dataset_span"],
            "metrics": metrics,
            "aggregate_weekly_metrics": aggregate_weekly_metrics,
            "overall_model_metrics": self.metadata.get("champion_reference"),
            "series": series,
            "seasonality_note": self.metadata.get("seasonality_note", ""),
        }


@lru_cache(maxsize=1)
def get_demand_backtest_service() -> DemandBacktestService:
    return DemandBacktestService()
