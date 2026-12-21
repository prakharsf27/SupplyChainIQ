# SupplyChainIQ — ML Integration Guide

## Reused Phase 3 Artifacts (No Retraining in API)

- `app/services/ml_service.py` lazy-loads and caches:
  1. `ml/inference/delivery_predictor.py` → `ml/artifacts/delivery/` (`xgboost` v1, threshold `0.50`, risk bands `Low < 0.50`, `Medium 0.50–<0.70`, `High >= 0.70`).
  2. `ml/inference/demand_forecaster.py` → `ml/artifacts/demand/` (`xgboost` v1, complete weeks through `2018-08-20`, `7d=1w`, `30d=4w`, `90d=13w`, empirical 80%/95% intervals).

## Input Validation & Leakage Protection

- `DeliveryPredictionInput` uses `ConfigDict(extra="forbid")`, rejecting any unexpected or post-delivery column (such as `delivered_customer_ts`) with HTTP `422`.
- All numeric inputs enforce valid domain bounds (`estimated_days > 0`, `total_price >= 0`, `purchase_month ∈ [1..12]`, `seller_prior_delay_rate ∈ [0..1]` or `null` for cold-start sellers).
- Forecast requests validate category names strictly against the 74 trained categories (`422` on unknown category).
- Every delivery prediction includes an explicit calibration advisory noting `scale_pos_weight=10.065`.
- Every demand forecast response explicitly labels granularity as `weekly_category` (not daily SKU).
