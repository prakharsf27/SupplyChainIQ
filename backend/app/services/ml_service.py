"""Lazy-cached wrapper around the Phase 3 ML inference modules (zero retraining in API)."""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

from app.core.config import ROOT_DIR, get_settings

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from ml.inference.delivery_predictor import DeliveryDelayPredictor  # noqa: E402
from ml.inference.demand_forecaster import DemandForecaster  # noqa: E402


@lru_cache(maxsize=1)
def get_delivery_predictor() -> DeliveryDelayPredictor:
    artifacts_dir: Path = get_settings().ml_artifacts_path / "delivery"
    return DeliveryDelayPredictor(artifacts_dir=artifacts_dir)


@lru_cache(maxsize=1)
def get_demand_forecaster() -> DemandForecaster:
    artifacts_dir: Path = get_settings().ml_artifacts_path / "demand"
    return DemandForecaster(artifacts_dir=artifacts_dir)
