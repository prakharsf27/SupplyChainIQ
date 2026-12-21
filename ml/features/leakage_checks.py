"""Reusable data leakage verification guards for ML pipelines."""

from __future__ import annotations

import pandas as pd

from ml.configs.ml_config import FORBIDDEN_DELIVERY_FEATURES


def assert_no_forbidden_delivery_columns(feature_cols: list[str]) -> None:
    leaked = sorted(set(feature_cols) & FORBIDDEN_DELIVERY_FEATURES)
    if leaked:
        raise ValueError(f"Post-delivery/target leakage detected in feature columns: {leaked}")


def assert_chronological_split(
    train_ts: pd.Series,
    val_ts: pd.Series,
    test_ts: pd.Series,
    label: str = "dataset",
) -> None:
    """Verify strict chronological ordering: max(train) <= min(val) and max(val) <= min(test)."""
    if len(train_ts) == 0 or len(val_ts) == 0 or len(test_ts) == 0:
        raise ValueError(f"Empty chronological split detected for {label}")
    if train_ts.max() > val_ts.min():
        raise ValueError(
            f"Chronological leakage in {label}: train max {train_ts.max()} > val min {val_ts.min()}"
        )
    if val_ts.max() > test_ts.min():
        raise ValueError(
            f"Chronological leakage in {label}: val max {val_ts.max()} > test min {test_ts.min()}"
        )
