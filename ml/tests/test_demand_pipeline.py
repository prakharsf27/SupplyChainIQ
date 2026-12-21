"""Automated tests for Demand Forecasting preprocessing, metrics, intervals, and serving."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ml.configs.ml_config import DEMAND_ARTIFACTS_DIR, DEMAND_DATASET_PATH
from ml.evaluation.demand_metrics import compute_forecast_metrics, compute_wape
from ml.inference.demand_forecaster import DemandForecaster
from ml.preprocessing.demand_prep import (
    build_rolling_origin_cutoffs,
    load_complete_demand_panel,
)


def test_demand_truncates_partial_trailing_weeks() -> None:
    raw = pd.read_parquet(DEMAND_DATASET_PATH)
    panel, meta = load_complete_demand_panel(raw)
    assert meta["dropped_partial_weeks"] == ["2018-08-27", "2018-09-03"]
    assert meta["dropped_partial_rows"] == 74 * 2
    assert panel["week_dt"].max() == pd.Timestamp("2018-08-20")
    assert meta["categories"] == 74


def test_rolling_origin_cutoffs_are_strictly_increasing() -> None:
    raw = pd.read_parquet(DEMAND_DATASET_PATH)
    panel, _ = load_complete_demand_panel(raw)
    cutoffs = build_rolling_origin_cutoffs(panel["week_dt"], n_folds=3, horizon_weeks=4)
    assert len(cutoffs) == 3
    assert cutoffs == sorted(cutoffs)
    assert cutoffs[-1] < panel["week_dt"].max()


def test_zero_safe_wape_and_forecast_metrics() -> None:
    assert compute_wape(np.zeros(5), np.array([1.0, 0.0, 0.0, 0.0, 0.0])) is None
    m = compute_forecast_metrics(np.array([10.0, 20.0, 0.0]), np.array([12.0, 18.0, 0.0]))
    assert m["mae"] == round(4.0 / 3.0, 4)
    assert m["wape"] == round(4.0 / 30.0, 4)


def test_saved_demand_artifact_serves_all_horizons() -> None:
    if not (Path(DEMAND_ARTIFACTS_DIR) / "latest_forecasts.parquet").is_file():
        pytest.skip("Demand forecast artifacts not trained yet")

    forecaster = DemandForecaster(DEMAND_ARTIFACTS_DIR)
    cats = forecaster.get_categories()
    assert len(cats) == 74

    for label, expected_steps in (("7d", 1), ("30d", 4), ("90d", 13)):
        f = forecaster.forecast("bed_bath_table", horizon=label)
        assert len(f) == expected_steps
        assert (f["predicted"] >= 0).all()
        assert (f["lower_80"] <= f["upper_80"]).all()
        assert (f["lower_95"] <= f["upper_95"]).all()

    with pytest.raises(ValueError, match="Unsupported horizon"):
        forecaster.forecast("bed_bath_table", horizon="180d")
