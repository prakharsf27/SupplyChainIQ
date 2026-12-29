"""Lazy-cached wrapper around the Phase 3 ML inference modules (zero retraining in API).

Heavy ML libraries (xgboost, shap, scikit-learn) are imported lazily inside getters
so base API startup RAM stays low on constrained free-tier containers.
"""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from app.core.config import ROOT_DIR, get_settings

if TYPE_CHECKING:
    from ml.inference.delivery_predictor import DeliveryDelayPredictor
    from ml.inference.demand_forecaster import DemandForecaster


def _ensure_root_on_path() -> None:
    if str(ROOT_DIR) not in sys.path:
        sys.path.insert(0, str(ROOT_DIR))


@lru_cache(maxsize=1)
def get_delivery_predictor() -> DeliveryDelayPredictor:
    _ensure_root_on_path()
    from ml.inference.delivery_predictor import DeliveryDelayPredictor

    artifacts_dir: Path = get_settings().ml_artifacts_path / "delivery"
    return DeliveryDelayPredictor(artifacts_dir=artifacts_dir)


@lru_cache(maxsize=1)
def get_demand_forecaster() -> DemandForecaster:
    _ensure_root_on_path()
    from ml.inference.demand_forecaster import DemandForecaster

    artifacts_dir: Path = get_settings().ml_artifacts_path / "demand"
    return DemandForecaster(artifacts_dir=artifacts_dir)
