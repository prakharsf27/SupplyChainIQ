"""Inference wrapper for loading and scoring the trained Delivery Delay model."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap

from ml.configs.ml_config import DELIVERY_ARTIFACTS_DIR
from ml.evaluation.delivery_metrics import assign_risk_bucket
from ml.preprocessing.delivery_prep import prepare_delivery_features


class DeliveryDelayPredictor:
    def __init__(self, artifacts_dir: Path = DELIVERY_ARTIFACTS_DIR) -> None:
        self.artifacts_dir = Path(artifacts_dir)
        self.model = joblib.load(self.artifacts_dir / "model.joblib")
        self.preprocessor = joblib.load(self.artifacts_dir / "preprocessor.joblib")
        self.metadata = json.loads((self.artifacts_dir / "metadata.json").read_text(encoding="utf-8"))
        self.schema = json.loads((self.artifacts_dir / "feature_schema.json").read_text(encoding="utf-8"))
        self.medium_cutoff = float(self.metadata["risk_thresholds"]["medium_cutoff"])
        self.high_cutoff = float(self.metadata["risk_thresholds"]["high_cutoff"])
        self.encoded_names: list[str] = self.schema["encoded_feature_names"]
        self._explainer: shap.TreeExplainer | None = None

    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        X = prepare_delivery_features(df)
        X_tx = self.preprocessor.transform(X)
        probs = self.model.predict_proba(X_tx)[:, 1]
        risk_levels = [
            assign_risk_bucket(float(p), self.medium_cutoff, self.high_cutoff) for p in probs
        ]
        return pd.DataFrame(
            {
                "delay_probability": np.round(probs, 4),
                "risk_level": risk_levels,
                "is_flagged_delayed": (probs >= self.medium_cutoff).astype(int),
            }
        )

    def explain_one(self, df_row: pd.DataFrame, top_k: int = 8) -> dict:
        if len(df_row) != 1:
            raise ValueError("explain_one expects a single-row DataFrame")
        X = prepare_delivery_features(df_row)
        X_tx = self.preprocessor.transform(X)
        prob = float(self.model.predict_proba(X_tx)[0, 1])

        if self._explainer is None:
            self._explainer = shap.TreeExplainer(self.model)
        sv = self._explainer.shap_values(X_tx)
        if isinstance(sv, list):
            row_sv = sv[1][0]
        elif sv.ndim == 3:
            row_sv = sv[0, :, 1]
        else:
            row_sv = sv[0]

        top_idx = np.argsort(np.abs(row_sv))[::-1][:top_k]
        return {
            "delay_probability": round(prob, 4),
            "risk_level": assign_risk_bucket(prob, self.medium_cutoff, self.high_cutoff),
            "top_factors": [
                {
                    "feature": self.encoded_names[i],
                    "shap_value": round(float(row_sv[i]), 5),
                    "direction": "increases_delay_risk" if row_sv[i] > 0 else "reduces_delay_risk",
                }
                for i in top_idx
            ],
        }
