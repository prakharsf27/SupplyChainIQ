# SupplyChainIQ — Demand Forecasting Report

> **Task:** Weekly product-category demand forecasting (`item_quantity`)
> **Dataset:** `data/gold/ml_features_demand.parquet` (`74` categories × `104` complete weeks through `2018-08-20`; `2` partial trailing weeks dropped)
> **Champion Model:** `xgboost` (selected by overall rolling-origin **WAPE**, registered in MLflow as `supplychainiq_demand_forecaster` v1)

## 1. Horizon Mapping & Data Hygiene

Because Olist is a marketplace dataset with sparse category-level daily volume, forecasts are produced at a **weekly category level** and mapped transparently to business horizons:

| Business Horizon | Weekly Forecast Steps | Aggregate Predicted Units (All 74 Categories) | 80% Empirical Interval |
| --- | --- | --- | --- |
| **`7d` (1 week)** | `1` | `1,451.4` | `[1,182.6, 2,219.5]` |
| **`30d` (~1 month)** | `4` | `6,638.0` | `[5,463.0, 9,546.9]` |
| **`90d` (~1 quarter)** | `13` | `22,430.8` | `[17,340.7, 34,391.4]` |

- **Incomplete trailing week truncation:** Weeks `2018-08-27` (`132` items) and `2018-09-03` (`1` item) are partial cutoff artifacts (`148` rows dropped) and were excluded prior to backtesting and final refit.
- **Zero-demand handling:** Missing category-weeks are filled with `0` (`42.86%` of original panel). **WAPE** is used instead of MAPE to avoid division-by-zero distortion.

## 2. Rolling-Origin Recursive Backtesting

- **Strategy:** `3` chronological forecast origins (`2018-05-28`, `2018-06-25`, `2018-07-23`), each forecasting `4` weeks ahead (`888` total category-week test observations, `20,458` actual units).
- **No future leakage:** Inside each 4-week horizon, predicted quantities feed recursively back as lag inputs (`lag_1w..8w`, rolling means/stds) rather than using actual future observations.

## 3. Model Comparison (Actual Measured Results)

| Model | Overall MAE | Overall RMSE | Overall WAPE | Bias | Top-20 Cat MAE | Top-20 Cat WAPE |
| --- | --- | --- | --- | --- | --- | --- |
| `seasonal_naive_4w` (baseline) | `9.1689` | `19.5919` | `39.80%` | `-1.12` | `26.2792` | `36.26%` |
| `naive` (baseline) | `7.3041` | `15.2347` | `31.70%` | `-1.88` | `20.3708` | `28.11%` |
| `lightgbm` | `7.0875` | `15.9231` | `30.76%` | `-1.58` | `20.3379` | `28.06%` |
| `random_forest` | `7.0203` | `15.5708` | `30.47%` | `-0.96` | `19.9539` | `27.53%` |
| **`xgboost` (champion)** | **`6.8984`** | **`15.6159`** | **`29.94%`** | **`-1.50`** | **`19.6996`** | **`27.18%`** |

### Fold-Level Stability (`xgboost`)

| Fold | Origin Cutoff | Actual Units | Predicted Units | MAE | RMSE | WAPE |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `2018-05-28` | `6,612` | `5,657.6` | `6.2613` | `16.9124` | `28.03%` |
| 2 | `2018-06-25` | `6,141` | `6,392.5` | `6.4627` | `12.3012` | `31.15%` |
| 3 | `2018-07-23` | `7,705` | `7,073.7` | `7.9713` | `17.1529` | `30.62%` |

## 4. Top-10 High-Volume Category Performance (`xgboost`)

| Category | Actual Units (12w) | Predicted Units (12w) | MAE | RMSE | WAPE | Bias |
| --- | --- | --- | --- | --- | --- | --- |
| `health_beauty` | `2,417` | `1,616.8` | `68.39` | `81.54` | `33.96%` | `-66.68` |
| `bed_bath_table` | `1,966` | `1,702.3` | `48.07` | `52.97` | `29.34%` | `-21.97` |
| `housewares` | `1,683` | `1,464.0` | `42.25` | `47.42` | `30.13%` | `-18.25` |
| `watches_gifts` | `1,364` | `1,259.0` | `20.83` | `25.17` | `18.32%` | `-8.75` |
| `sports_leisure` | `1,300` | `1,356.7` | `22.15` | `26.61` | `20.44%` | `+4.72` |
| `furniture_decor` | `1,222` | `1,378.6` | `26.90` | `31.88` | `26.41%` | `+13.05` |
| `computers_accessories` | `1,215` | `1,187.1` | `23.25` | `25.68` | `22.96%` | `-2.33` |
| `auto` | `971` | `880.7` | `19.64` | `23.27` | `24.27%` | `-7.53` |
| `telephony` | `698` | `656.9` | `17.01` | `21.08` | `29.25%` | `-3.43` |
| `baby` | `633` | `633.8` | `10.61` | `13.20` | `20.12%` | `+0.07` |

Full 74-category breakdown: `ml/artifacts/demand/category_metrics.csv`.

## 5. Uncertainty Intervals

Empirical 80% (`q10`/`q90`) and 95% (`q025`/`q975`) residual quantiles are derived from out-of-sample rolling-origin residuals per horizon step (`1..4`). For horizon steps `5..13`, residual spread is conservatively widened by `√(step / 4)` and floored at `0`.
