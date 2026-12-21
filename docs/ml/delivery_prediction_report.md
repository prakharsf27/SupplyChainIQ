# SupplyChainIQ — Delivery Delay Prediction Report

> **Task:** Binary Classification (`is_delayed = delivered_customer_ts > estimated_delivery_ts`)
> **Dataset:** `data/gold/ml_features_delivery.parquet` (`96,282` delivered orders × `30` columns)
> **Champion Model:** `xgboost` (selected strictly by **validation PR-AUC**, registered in MLflow as `supplychainiq_delivery_delay_classifier` v1)
> **Leakage Status:** Strictly verified — zero post-delivery timestamps, carrier dates, review scores, or future seller outcomes.

## 1. Chronological Split & Temporal Shift Profile

| Partition | Rows | Date Range (UTC) | Positive Rate (`is_delayed`) |
| --- | --- | --- | --- |
| **Train (70%)** | `67,397` | `2016-09-15` → `2018-04-15` | `9.04%` |
| **Validation (15%)** | `14,442` | `2018-04-15` → `2018-06-20` | `5.38%` |
| **Test (15%)** | `14,443` | `2018-06-20` → `2018-08-29` | `6.61%` |

> **Critical Insight:** Train includes the **Feb–Mar 2018 delay spike** (`15.99%` / `21.36%`), whereas Validation (`5.38%`) and Test (`6.61%`) operate in a lower-delay regime (with a rebound to `10.47%` in Aug 2018). This genuine non-stationarity explains why random-split metrics would severely overstate real-world performance.

## 2. Feature Engineering & Missing Value Strategy

- **Allowlisted inputs:** `22` raw numeric pre-delivery features + `2` missingness flags (`is_cold_start_seller`, `is_geo_missing`) + `4` categoricals (`primary_category_en`, `customer_state`, `primary_seller_state`, `primary_payment_type`) → **`141` encoded features** after `OneHotEncoder(min_frequency=15, handle_unknown="ignore")`.
- **Excluded explicitly:** `order_id`, `purchase_ts`, `purchase_year` (cannot extrapolate future years), and all forbidden post-delivery columns.
- **Missingness observed & handled (train-only imputation):**
  - `seller_prior_delay_rate`: `5,261` nulls (cold-start sellers, `7.20%` delay rate vs `8.18%` warm) → `is_cold_start_seller` flag + train median imputation.
  - `haversine_distance_km`: `479` nulls (unmatched zip prefixes, `10.65%` delay rate) → `is_geo_missing` flag + train median imputation.
  - `avg_photos_qty`: `1,331` nulls; `payment_value_total` / `max_installments` / `primary_payment_type`: `1` null each.

## 3. Model Comparison (Actual Measured Results)

### Validation Set (Default `threshold = 0.50` & Optimal Validation `F1` Threshold)

| Model | Val PR-AUC | Val ROC-AUC | Val Acc (0.50) | Val Best Threshold | Val P | Val R | Val F1 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `logistic_regression` (baseline) | `0.1256` | `0.7271` | `0.5953` | `0.65` | `0.1284` | `0.4569` | `0.2005` |
| `random_forest` | `0.1469` | `0.7274` | `0.9384` | `0.40` | `0.1608` | `0.3282` | `0.2158` |
| **`xgboost` (champion)** | **`0.1573`** | **`0.7526`** | **`0.8773`** | **`0.50`** | **`0.1694`** | **`0.3282`** | **`0.2235`** |

### Chronological Holdout Test Set (`14,443` orders, `6.61%` positive baseline)

| Model | Threshold | Test Acc | Test P | Test R | Test F1 | Test ROC-AUC | Test PR-AUC | CM (`TN/FP/FN/TP`) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `logistic_regression` | `0.50` | `0.4835` | `0.0918` | `0.7654` | `0.1639` | `0.6432` | `0.1000` | `6252/7236/224/731` |
| `logistic_regression` | `0.65` (val-tuned) | `0.7190` | `0.0986` | `0.3990` | `0.1581` | `0.6432` | `0.1000` | `10003/3485/574/381` |
| `random_forest` | `0.50` | `0.9095` | `0.0829` | `0.0366` | `0.0508` | `0.5958` | `0.0797` | `13101/387/920/35` |
| `random_forest` | `0.40` (val-tuned) | `0.8016` | `0.0655` | `0.1508` | `0.0913` | `0.5958` | `0.0797` | `11434/2054/811/144` |
| **`xgboost` (champion)** | **`0.50` (val-tuned)** | **`0.8024`** | **`0.1032`** | **`0.2586`** | **`0.1476`** | **`0.6779`** | **`0.1047`** | **`11342/2146/708/247`** |

> **Key Takeaway:** Against a `6.61%` random PR-AUC baseline, **XGBoost achieves `0.1047` PR-AUC (~1.58× lift)** and **`0.6779` ROC-AUC** on an unseen future period under real distribution shift. Random Forest overfit the training period (`val ROC-AUC 0.7274 → test 0.5958`), while Logistic Regression generalized competitively on recall (`0.7654` at `t=0.50`) at the cost of a `55%` flag rate.

## 4. Operational Risk Thresholds (`xgboost`)

Selected from validation curve (`ml/artifacts/delivery/metrics.json`):
- **Low Risk:** `< 0.50`
- **Medium Risk:** `0.50` to `< 0.70`
- **High Risk:** `>= 0.70`

*(Operations teams wanting higher recall — e.g., catching ~74% of delays during peak season — can shift the alert threshold down to `0.35` using the saved validation threshold curve.)*

## 5. SHAP Global Feature Importance (Top 10, `n = 1,000` test sample)

| Rank | Feature | Mean `\|SHAP\|` | Interpretation |
| --- | --- | --- | --- |
| 1 | `num__purchase_month` | `0.6139` | Captures seasonal / macroeconomic delay regimes |
| 2 | `num__estimated_days` | `0.4461` | Tighter promised SLA increases delay probability |
| 3 | `num__haversine_distance_km` | `0.1894` | Longer shipping corridors increase delay risk |
| 4 | `cat__customer_state_SP` | `0.1717` | São Paulo fulfillment hub proximity advantage |
| 5 | `num__seller_prior_delay_rate` | `0.1592` | Leak-free historical marketplace seller reliability |
| 6 | `num__total_freight_value` | `0.1014` | Heavy/distant carrier-cost signal |
| 7 | `num__is_same_state` | `0.0835` | Intra-state vs cross-state transit risk |
| 8 | `cat__customer_state_MG` | `0.0780` | Regional Minas Gerais transit pattern |
| 9 | `cat__customer_state_RJ` | `0.0715` | Regional Rio de Janeiro delivery volatility |
| 10 | `cat__primary_seller_state_SP` | `0.0530` | Origin hub effect |

## 6. Key Observation for Future Iteration

`num__purchase_month` dominates global SHAP importance (`0.6139`), largely because early-2018 months (`Feb/Mar 2018`) suffered severe delays while mid-2018 improved dramatically. Replacing raw ordinal month with cyclic encodings + adding rolling network congestion indicators + time-decayed sample weights is the highest-leverage next improvement.
