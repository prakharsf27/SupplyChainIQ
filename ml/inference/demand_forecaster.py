"""Inference wrapper for serving saved weekly category demand forecasts."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from ml.configs.ml_config import DEMAND_ARTIFACTS_DIR, FORECAST_HORIZONS_WEEKS


class DemandForecaster:
    def __init__(self, artifacts_dir: Path = DEMAND_ARTIFACTS_DIR) -> None:
        self.artifacts_dir = Path(artifacts_dir)
        self.metadata = json.loads((self.artifacts_dir / "metadata.json").read_text(encoding="utf-8"))
        self.forecasts = pd.read_parquet(self.artifacts_dir / "latest_forecasts.parquet")

    def get_categories(self) -> list[str]:
        return sorted(self.forecasts["category_name_en"].unique().tolist())

    def forecast(self, category: str, horizon: str = "30d") -> pd.DataFrame:
        if horizon not in FORECAST_HORIZONS_WEEKS:
            raise ValueError(f"Unsupported horizon '{horizon}'. Choose from {list(FORECAST_HORIZONS_WEEKS)}")
        max_step = FORECAST_HORIZONS_WEEKS[horizon]
        sub = self.forecasts.loc[
            (self.forecasts["category_name_en"] == category)
            & (self.forecasts["horizon_step"] <= max_step)
        ].sort_values("horizon_step")
        if sub.empty:
            raise KeyError(f"No forecasts available for category '{category}'")
        return sub.reset_index(drop=True)
