"""Automated tests for Delivery Delay preprocessing, leakage checks, metrics, and trained inference."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ml.configs.ml_config import DELIVERY_ARTIFACTS_DIR, DELIVERY_DATASET_PATH
from ml.evaluation.delivery_metrics import (
    analyze_thresholds,
    assign_risk_bucket,
    compute_classification_metrics,
)
from ml.features.leakage_checks import (
    assert_chronological_split,
    assert_no_forbidden_delivery_columns,
)
from ml.inference.delivery_predictor import DeliveryDelayPredictor
from ml.preprocessing.delivery_prep import (
    ALL_MODEL_FEATURES,
    build_delivery_preprocessor,
    chronological_delivery_split,
)


def test_no_forbidden_delivery_features() -> None:
    assert_no_forbidden_delivery_columns(ALL_MODEL_FEATURES)
    with pytest.raises(ValueError, match="leakage detected"):
        assert_no_forbidden_delivery_columns(["total_price", "delivered_customer_ts"])


def test_chronological_split_guard_rejects_overlap() -> None:
    with pytest.raises(ValueError, match="Chronological leakage"):
        assert_chronological_split(
            pd.Series(pd.to_datetime(["2018-01-01", "2018-01-10"])),
            pd.Series(pd.to_datetime(["2018-01-05", "2018-01-15"])),
            pd.Series(pd.to_datetime(["2018-01-20"])),
        )


def test_delivery_split_and_train_only_imputation() -> None:
    df = pd.read_parquet(DELIVERY_DATASET_PATH)
    split = chronological_delivery_split(df)
    assert split.train_ts.max() <= split.val_ts.min()
    assert split.val_ts.max() <= split.test_ts.min()
    assert "is_cold_start_seller" in split.X_train.columns
    assert "is_geo_missing" in split.X_train.columns

    prep = build_delivery_preprocessor(scale_numeric=False)
    X_tr = prep.fit_transform(split.X_train.head(500))
    X_te = prep.transform(split.X_test.head(100))
    assert not np.isnan(X_tr).any()
    assert not np.isnan(X_te).any()


def test_classification_metrics_and_threshold_analysis() -> None:
    y_true = np.array([0, 0, 0, 1, 1, 0, 1, 0])
    y_prob = np.array([0.1, 0.2, 0.3, 0.8, 0.6, 0.4, 0.9, 0.2])
    m = compute_classification_metrics(y_true, y_prob, threshold=0.5)
    assert m["precision"] == 1.0
    assert m["recall"] == 1.0
    assert m["f1"] == 1.0
    assert m["confusion_matrix"] == {"tn": 5, "fp": 0, "fn": 0, "tp": 3}

    curve, best = analyze_thresholds(y_true, y_prob)
    assert len(curve) > 5
    assert best["f1"] == 1.0
    assert assign_risk_bucket(0.1, medium_threshold=0.4, high_threshold=0.7) == "Low"
    assert assign_risk_bucket(0.5, medium_threshold=0.4, high_threshold=0.7) == "Medium"
    assert assign_risk_bucket(0.8, medium_threshold=0.4, high_threshold=0.7) == "High"


def test_saved_delivery_artifact_loads_predicts_and_explains() -> None:
    if not (Path(DELIVERY_ARTIFACTS_DIR) / "model.joblib").is_file():
        pytest.skip("Delivery model artifact not trained yet")

    predictor = DeliveryDelayPredictor(DELIVERY_ARTIFACTS_DIR)
    sample = pd.read_parquet(DELIVERY_DATASET_PATH).tail(5)
    preds = predictor.predict(sample)
    assert len(preds) == 5
    assert preds["delay_probability"].between(0.0, 1.0).all()
    assert set(preds["risk_level"]).issubset({"Low", "Medium", "High"})

    exp = predictor.explain_one(sample.iloc[[0]])
    assert 0.0 <= exp["delay_probability"] <= 1.0
    assert len(exp["top_factors"]) == 8
