# SupplyChainIQ — Model Comparison Summary

## 1. Delivery Delay Classification (Holdout Test Set, `n = 14,443`, `6.61%` Positive)

| Model | Val PR-AUC | Test PR-AUC | Test ROC-AUC | Val-Tuned Threshold | Test Precision | Test Recall | Test F1 | Selection |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `logistic_regression` | `0.1256` | `0.1000` | `0.6432` | `0.65` | `0.0986` | `0.3990` | `0.1581` | Baseline |
| `random_forest` | `0.1469` | `0.0797` | `0.5958` | `0.40` | `0.0655` | `0.1508` | `0.0913` | Rejected (overfit) |
| **`xgboost`** | **`0.1573`** | **`0.1047`** | **`0.6779`** | **`0.50`** | **`0.1032`** | **`0.2586`** | **`0.1476`** | **Champion** |

**Winner Justification:** `xgboost` achieved the highest validation **and** test PR-AUC (`0.1573` / `0.1047`) and highest ROC-AUC (`0.6779`) with native SHAP `TreeExplainer` support. Note that `logistic_regression` remains a strong interpretable benchmark with higher recall when operating at `t=0.50` (`0.7654`, at a `55%` flag rate).

## 2. Weekly Category Demand Forecasting (3×4w Rolling-Origin Backtest, `n = 888`)

| Model | Overall MAE | Overall RMSE | Overall WAPE | Top-20 Cat WAPE | Improvement vs Naive (WAPE) | Selection |
| --- | --- | --- | --- | --- | --- | --- |
| `seasonal_naive_4w` | `9.1689` | `19.5919` | `39.80%` | `36.26%` | `+8.10 pp` worse | Baseline |
| `naive` | `7.3041` | `15.2347` | `31.70%` | `28.11%` | `0.00 pp` | Baseline |
| `lightgbm` | `7.0875` | `15.9231` | `30.76%` | `28.06%` | `-0.94 pp` better | Challenger |
| `random_forest` | `7.0203` | `15.5708` | `30.47%` | `27.53%` | `-1.23 pp` better | Challenger |
| **`xgboost`** | **`6.8984`** | **`15.6159`** | **`29.94%`** | **`27.18%`** | **`-1.76 pp` better** | **Champion** |

**Winner Justification:** `xgboost` achieved the lowest overall MAE (`6.8984`), lowest overall WAPE (`29.94%`), and lowest top-20 active category WAPE (`27.18%`), consistently outperforming both naive baselines across rolling-origin folds.
