# SupplyChainIQ — ML Architecture (Phase 3)

## Overview

Phase 3 implements two independent, leak-free, MLflow-tracked machine learning pipelines operating directly on the verified Phase 2 Gold Parquet feature tables:

```mermaid
flowchart LR
    G1["data/gold/<br/>ml_features_delivery.parquet<br/>(96,282 x 30)"]
    G2["data/gold/<br/>ml_features_demand.parquet<br/>(7,844 x 18)"]

    subgraph Delivery["Delivery Delay Pipeline"]
        DP["delivery_prep.py<br/>Allowlist + Flags +<br/>70/15/15 Chrono Split"]
        DT["train_delivery.py<br/>LogReg / RF / XGBoost<br/>Val-PR-AUC Selection +<br/>Threshold Tuning"]
        DS["SHAP Explainer<br/>Global + Local Factors"]
        DA["ml/artifacts/delivery/<br/>model + preprocessor +<br/>schema + metadata + SHAP"]
    end

    subgraph Demand["Demand Forecasting Pipeline"]
        FP["demand_prep.py<br/>Truncate Partial Weeks +<br/>3x4w Rolling Origins"]
        FT["train_demand.py<br/>Naive / SNaive4w / RF /<br/>XGBoost / LightGBM"]
        FI["Empirical Residual<br/>80% & 95% Intervals"]
        FA["ml/artifacts/demand/<br/>model + preprocessor +<br/>forecasts (1w/4w/13w)"]
    end

    MLF[("Local MLflow Tracking<br/>mlruns/ + Model Registry")]

    G1 --> DP --> DT --> DS --> DA
    G2 --> FP --> FT --> FI --> FA
    DT --> MLF
    FT --> MLF
```

## Module Layout

| Path | Responsibility |
| --- | --- |
| `ml/configs/ml_config.py` | Shared paths, seeds, chronological split fractions, horizon mapping, forbidden column list |
| `ml/features/leakage_checks.py` | Automated post-delivery and chronological overlap guards |
| `ml/preprocessing/delivery_prep.py` | Cold-start & geo-missing flags, chronological split, train-only `ColumnTransformer` |
| `ml/preprocessing/demand_prep.py` | Partial-week truncation (`2018-08-20`), lag/rolling/calendar recomputation, rolling cutoffs |
| `ml/evaluation/delivery_metrics.py` | Accuracy, Precision, Recall, F1, ROC-AUC, PR-AUC, Confusion Matrix, threshold curve, risk buckets |
| `ml/evaluation/demand_metrics.py` | Zero-safe WAPE, MAE, RMSE, Bias, overall & category-level breakdowns |
| `ml/training/train_delivery.py` | End-to-end training, comparison, threshold tuning, SHAP, artifact export, MLflow logging |
| `ml/training/train_demand.py` | Rolling-origin recursive backtesting, intervals, horizon forecasts, MLflow logging |
| `ml/inference/delivery_predictor.py` | Production-ready loader for probability scoring, risk bands, and per-order SHAP factors |
| `ml/inference/demand_forecaster.py` | Production-ready loader serving `7d` (1w), `30d` (4w), and `90d` (13w) category forecasts |

## MLflow Experiment Registry

- **Tracking URI:** `file://<repo>/mlruns`
- **Registered Models:**
  - `supplychainiq_delivery_delay_classifier` — **Version 1** (`xgboost`)
  - `supplychainiq_demand_forecaster` — **Version 1** (`xgboost`)
- *(Note: `mlruns/` and `ml/artifacts/` are gitignored; `ml/reports/*.json` and `docs/ml/*.md` preserve reproducible summary metrics.)*
