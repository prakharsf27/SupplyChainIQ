# SupplyChainIQ — Model Evaluation Methodology & Verification

## 1. Evaluation Principles

- **Zero random splitting:** Delivery Delay uses a strict `70% / 15% / 15%` chronological split; Demand Forecasting uses `3` expanding-window rolling-origin folds (`4`-week recursive horizon).
- **Zero leakage:** Post-delivery columns are blocked programmatically (`assert_no_forbidden_delivery_columns`), chronological overlap is blocked (`assert_chronological_split`), and all imputers/scalers/encoders fit exclusively on training partitions.
- **Imbalance-appropriate metrics:** Accuracy is reported for completeness but never used for model selection on the `8.13%` positive-class delay dataset. Model selection uses **validation PR-AUC**, and threshold selection uses **validation F1**.
- **Zero-safe forecasting metrics:** WAPE replaces MAPE because `42.86%` of category-weeks have zero observed demand.
- **No test-set tuning:** Champion selection and operational classification thresholds are locked from validation/backtest partitions before reporting holdout metrics.

## 2. Automated Test Suite Results (`pytest ml/tests -v`)

Executed against the **real trained artifacts**: **`9 / 9 PASSED` in `3.83s`**:

- `test_no_forbidden_delivery_features` — PASSED
- `test_chronological_split_guard_rejects_overlap` — PASSED
- `test_delivery_split_and_train_only_imputation` — PASSED
- `test_classification_metrics_and_threshold_analysis` — PASSED
- `test_saved_delivery_artifact_loads_predicts_and_explains` — PASSED (loads XGBoost artifact, outputs probabilities & risk bands, generates 8 SHAP factors)
- `test_demand_truncates_partial_trailing_weeks` — PASSED (`2018-08-27`, `2018-09-03` dropped)
- `test_rolling_origin_cutoffs_are_strictly_increasing` — PASSED
- `test_zero_safe_wape_and_forecast_metrics` — PASSED
- `test_saved_demand_artifact_serves_all_horizons` — PASSED (`7d`=1w, `30d`=4w, `90d`=13w for all 74 categories with ordered intervals)
