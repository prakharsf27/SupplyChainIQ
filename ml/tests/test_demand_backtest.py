"""Tests for leak-free demand backtesting, metrics, zero-demand handling, and incomplete weeks."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from ml.configs.ml_config import DEMAND_ARTIFACTS_DIR, DEMAND_DATASET_PATH, DEMAND_LAST_COMPLETE_WEEK
from ml.evaluation.demand_metrics import compute_backtest_metrics
from ml.preprocessing.demand_prep import load_complete_demand_panel
from ml.training.run_demand_backtest import run_backtest_for_cutoff


def test_compute_backtest_metrics_exact_values_and_zero_handling() -> None:
    y_true = np.array([10.0, 0.0, 20.0, 30.0])
    y_pred = np.array([12.0, 5.0, 15.0, 30.0])
    lo = np.array([8.0, 0.0, 14.0, 25.0])
    hi = np.array([15.0, 6.0, 22.0, 35.0])
    baseline = np.array([10.0, 10.0, 10.0, 10.0])

    m = compute_backtest_metrics(y_true, y_pred, lo, hi, baseline)
    assert m["n_observations"] == 4
    assert m["n_zero_actuals"] == 1
    assert m["mape_n_nonzero"] == 3
    assert m["mape_excluded_zeros"] == 1
    # abs errs = [2, 5, 5, 0] -> sum=12, total=60 -> WAPE=0.20, MAE=3.0
    assert m["wape"] == 0.2
    assert m["mae"] == 3.0
    assert m["normalized_score"] == 80.0
    # MAPE on [10, 20, 30]: (0.2 + 0.25 + 0.0) / 3 = 0.15
    assert m["mape"] == 0.15
    # Bias = mean([2, 5, -5, 0]) = 0.5
    assert m["bias"] == 0.5
    # All 4 actuals lie inside [lo, hi]
    assert m["coverage_80"] == 1.0
    # Baseline abs errs = [0, 10, 10, 20] -> sum=40 / 60 = 0.6667
    assert m["baseline_wape"] == 0.6667
    assert m["wape_improvement_vs_baseline"] == round(0.6667 - 0.2, 4)


def test_compute_backtest_metrics_all_zero_actuals() -> None:
    m = compute_backtest_metrics(np.array([0.0, 0.0]), np.array([1.0, 2.0]))
    assert m["wape"] is None
    assert m["mape"] is None
    assert m["normalized_score"] is None
    assert m["mape_excluded_zeros"] == 2
    assert m["mae"] == 1.5


def test_incomplete_trailing_weeks_excluded() -> None:
    raw = pd.read_parquet(DEMAND_DATASET_PATH)
    panel, meta = load_complete_demand_panel(raw, last_complete_week=DEMAND_LAST_COMPLETE_WEEK)
    assert meta["last_complete_week"] == "2018-08-20"
    assert "2018-08-27" in meta["dropped_partial_weeks"]
    assert "2018-09-03" in meta["dropped_partial_weeks"]
    assert panel["week_dt"].max() <= pd.Timestamp("2018-08-20")


def test_backtest_no_future_data_leakage() -> None:
    raw = pd.read_parquet(DEMAND_DATASET_PATH)
    panel, _ = load_complete_demand_panel(raw, last_complete_week=DEMAND_LAST_COMPLETE_WEEK)
    cutoff = "2018-07-23"

    clean_out, _ = run_backtest_for_cutoff(panel, cutoff)

    # Severely corrupt all post-cutoff actuals; predictions, baseline, and intervals must stay identical.
    corrupted = panel.copy()
    mask = corrupted["week_dt"] > pd.Timestamp(cutoff)
    corrupted.loc[mask, "item_quantity"] = corrupted.loc[mask, "item_quantity"] * 100.0 + 5000.0
    corrupted_out, _ = run_backtest_for_cutoff(corrupted, cutoff)

    pd.testing.assert_series_equal(clean_out["predicted"], corrupted_out["predicted"])
    pd.testing.assert_series_equal(
        clean_out["baseline_predicted"], corrupted_out["baseline_predicted"]
    )
    pd.testing.assert_series_equal(clean_out["lower_80"], corrupted_out["lower_80"])
    pd.testing.assert_series_equal(clean_out["upper_80"], corrupted_out["upper_80"])


def test_persisted_backtest_artifacts_exist_and_aligned() -> None:
    meta_path = DEMAND_ARTIFACTS_DIR / "backtest_metadata.json"
    res_path = DEMAND_ARTIFACTS_DIR / "backtest_results.parquet"
    hist_path = DEMAND_ARTIFACTS_DIR / "backtest_history.parquet"
    assert meta_path.is_file()
    assert res_path.is_file()
    assert hist_path.is_file()

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    res = pd.read_parquet(res_path)
    hist = pd.read_parquet(hist_path)

    assert meta["dataset_span"]["last_complete_week"] == "2018-08-20"
    assert res["week_start_date"].max() <= "2018-08-20"
    assert hist["week_start_date"].max() <= "2018-08-20"
    assert (res["week_start_date"] > res["cutoff_date"]).all()
