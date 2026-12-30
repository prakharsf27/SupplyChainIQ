# 03 — Machine Learning Validation & Evaluation

All metrics in this document are extracted directly from the saved artifact files under `ml/artifacts/delivery/` and `ml/artifacts/demand/`. **No metrics are fabricated.**

---

## Part A: Delivery Delay Prediction (Binary Classification)

### 1. Problem Formulation & Target Variable
- **Objective:** Predict at order-placement time (pre-delivery) whether an eligible order will arrive **after** its estimated delivery date (`is_delayed = 1`).
- **Dataset:** `data/gold/ml_features_delivery.parquet` — **`96,282` delivered orders × `30` columns**.
- **Class imbalance:** Overall positive class ≈ `8.13%` (`train`: **`9.04%`**, `val`: **`5.38%`**, `test`: **`6.61%`**).
- **Anti-leakage controls (`ml/configs/ml_config.py`, `ml/features/leakage_checks.py`):**
  - Strictly excluded columns: `delivered_customer_ts`, `delivered_carrier_ts`, `order_delivered_customer_date`, `order_delivered_carrier_date`, `delivery_days`, `delay_days`, `review_score`, `avg_review_score`, `order_status`, `is_delayed`.
  - `purchase_year` is excluded because tree/linear models cannot extrapolate future years.
  - Imputation (`SimpleImputer(strategy="median")` / constant `"missing"`), scaling (`StandardScaler` for LR), and `OneHotEncoder(handle_unknown="ignore", min_frequency=15)` are fit **strictly on the training partition** (`141` encoded features).

### 2. Feature Engineering (`ml/preprocessing/delivery_prep.py`)
- **22 raw numeric features:** `purchase_month`, `purchase_quarter`, `purchase_dayofweek`, `purchase_hour`, `purchase_is_weekend`, `is_same_state`, `haversine_distance_km`, `item_count`, `distinct_sellers`, `distinct_products`, `total_price`, `total_freight_value`, `freight_ratio`, `total_weight_g`, `total_volume_cm3`, `avg_photos_qty`, `payment_value_total`, `max_installments`, `estimated_days`, `seller_prior_delivered_count`, `seller_prior_delayed_count`, `seller_prior_delay_rate` *(all seller priors strictly backward-looking)*.
- **2 engineered missingness flags:** `is_cold_start_seller`, `is_geo_missing`.
- **4 categorical features:** `primary_category_en`, `customer_state`, `primary_seller_state`, `primary_payment_type`.

### 3. Chronological Train / Validation / Test Split (`70% / 15% / 15%`)

| Partition | Rows | Purchase Date Range (UTC) | Positive Rate (`is_delayed`) |
| --- | ---: | --- | ---: |
| **Train** | `67,397` | `2016-09-15` to `2018-04-15` | `9.04%` |
| **Validation** | `14,442` | `2018-04-15` to `2018-06-20` | `5.38%` |
| **Test** *(held out)* | `14,443` | `2018-06-20` to `2018-08-29` | `6.61%` |

### 4. Algorithms, Hyperparameters & Evaluation Results

#### Validation Set (`n = 14,442`, threshold `0.50`)

| Model | Key Hyperparameters | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | Confusion Matrix (`TN / FP / FN / TP`) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **Logistic Regression** | `class_weight="balanced"`, `C=0.5`, `max_iter=1000` | `0.5953` | `0.0922` | `0.7375` | `0.1639` | `0.7271` | `0.1256` | `8,024 / 5,641 / 204 / 573` |
| **Random Forest** | `n_estimators=250`, `max_depth=16`, `min_samples_leaf=5`, `class_weight="balanced_subsample"` | `0.9384` | `0.2802` | `0.0927` | `0.1393` | `0.7274` | `0.1469` | `13,480 / 185 / 705 / 72` |
| **XGBoost (Champion)** | `n_estimators=400`, `best_iteration=100`, `max_depth=5`, `lr=0.05`, `subsample=0.8`, `colsample_bytree=0.8`, `scale_pos_weight=10.065` | `0.8773` | `0.1694` | `0.3282` | **`0.2235`** | **`0.7526`** | **`0.1573`** | `12,415 / 1,250 / 522 / 255` |

*(Validation-tuned F1 thresholds: LR `0.65`, RF `0.40`, XGBoost `0.50`.)*

#### Held-Out Chronological Test Set (`n = 14,443`)

| Model | Threshold | Accuracy | Precision | Recall | F1 | ROC-AUC | PR-AUC | Confusion Matrix (`TN / FP / FN / TP`) | Pred. Pos. Rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| **Logistic Regression** | `0.50` | `0.4835` | `0.0918` | `0.7654` | `0.1639` | `0.6432` | `0.1000` | `6,252 / 7,236 / 224 / 731` | `55.16%` |
| **Logistic Regression** *(tuned)* | `0.65` | `0.7190` | `0.0986` | `0.3990` | `0.1581` | `0.6432` | `0.1000` | `10,003 / 3,485 / 574 / 381` | `26.77%` |
| **Random Forest** | `0.50` | `0.9095` | `0.0829` | `0.0366` | `0.0508` | `0.5958` | `0.0797` | `13,101 / 387 / 920 / 35` | `2.92%` |
| **Random Forest** *(tuned)* | `0.40` | `0.8016` | `0.0655` | `0.1508` | `0.0913` | `0.5958` | `0.0797` | `11,434 / 2,054 / 811 / 144` | `15.22%` |
| **XGBoost (Champion)** | **`0.50`** | `0.8024` | **`0.1032`** | `0.2586` | `0.1476` | **`0.6779`** | **`0.1047`** | `11,342 / 2,146 / 708 / 247` | `16.57%` |

- **Champion selection rationale:** XGBoost achieves the highest **validation** `PR-AUC` (`0.1573`), `ROC-AUC` (`0.7526`), and `F1` (`0.2235`), and retains the highest **test** `PR-AUC` (`0.1047`), `ROC-AUC` (`0.6779`), and `Precision` (`0.1032`) among all evaluated algorithms.
- **Operational risk bands (`ml/artifacts/delivery/metadata.json`):** `Low`: `< 0.50` · `Medium`: `0.50 to < 0.70` · `High`: `≥ 0.70`.

### 5. Global SHAP Analysis (`ml/artifacts/delivery/shap_global.json`)

Top 10 features by mean absolute SHAP contribution (log-odds space):

| Rank | Encoded Feature | Mean `\|SHAP\|` | Interpretation |
| ---: | --- | ---: | --- |
| 1 | `num__purchase_month` | `0.6139` | Strong seasonal/regime sensitivity (major driver of temporal shift) |
| 2 | `num__estimated_days` | `0.4461` | Promised delivery window directly shapes delay probability |
| 3 | `num__haversine_distance_km` | `0.1894` | Longer seller-to-customer routes carry higher transit risk |
| 4 | `cat__customer_state_SP` | `0.1717` | Largest logistics hub; distinct fulfillment profile |
| 5 | `num__seller_prior_delay_rate` | `0.1592` | Backward-looking seller reliability signal |
| 6 | `num__total_freight_value` | `0.1014` | Proxy for weight, carrier tier, and distance |
| 7 | `num__is_same_state` | `0.0835` | Intra-state vs. inter-state shipping friction |
| 8 | `cat__customer_state_MG` | `0.0780` | Regional corridor effect |
| 9 | `cat__customer_state_RJ` | `0.0715` | Regional corridor effect (historically elevated delay rate) |
| 10 | `cat__primary_seller_state_SP` | `0.0530` | Origin hub concentration |

### 6. Honest Weaknesses & Distribution Shift
- **Temporal degradation:** Validation-to-test `ROC-AUC` dropped from `0.7526` → `0.6779` and `PR-AUC` dropped from `0.1573` → `0.1047`. Heavy reliance on `purchase_month` reflects non-stationary operational shifts in 2018 Brazil logistics (e.g., carrier disruptions and changing estimated-delivery policies).
- **Low absolute precision (`10.32%` on test):** Even above baseline prevalence (`6.61%`, ~`1.56×` lift), ~9 out of 10 flagged orders arrive on time. Predictions must be framed as **risk-triage decision support**, never guaranteed outcomes.
- **Unobserved external confounders:** Carrier identity, weather, strikes, traffic, warehouse stockouts, and dispatch latency are absent from Olist.
- **Note on accuracy:** Raw accuracy (`90.95%` for RF @ 0.50!) is **misleading** under 6.6% class imbalance — RF caught only `3.66%` (`35/955`) of actual delays! That is why `PR-AUC`, `Recall`, and `F1` govern evaluation.

---

## Part B: Weekly Category Demand Forecasting (Regression)

### 1. Problem Formulation & Incomplete Trailing Week Investigation
- **Objective:** Forecast weekly item quantities across **`74` product categories**.
- **Horizons:** `7d` = `1 week`, `30d` = `4 weeks`, `90d` = `13 weeks` (strictly **weekly category-level**, NOT daily SKU-level).
- **Dataset:** `data/gold/ml_features_demand.parquet` — `7,844` rows (`74` categories × `106` weeks, `2016-08-29` to `2018-09-03`).
- **Critical data quality discovery (`DEMAND_LAST_COMPLETE_WEEK = "2018-08-20"`):**
  - `2018-08-27`: **132 items**, `31` active categories (data ends mid-week; `0` items Aug 30–31, no Sep 1–2 rows).
  - `2018-09-03`: **1 item**, `1` active category.
  - Both trailing partial weeks (`148` rows) are **excluded** from training, forecasting, backtesting, and the `ForecastsPage` actuals chart, leaving **`7,696` complete rows (`104` weeks)**.
- **Root cause of the November 2018 forecast spike (`2018-11-19`: `3,155.93` predicted units):** Olist contains **one** Black Friday week (`2017-11-20`: `3,490` items, `2,992` orders, `week_of_year = 47`). Recursive step 13 from `2018-08-20` lands on `2018-11-19` (`week_of_year = 47`), so calendar features reproduce that single observed peak.

### 2. Feature Engineering (`ml/preprocessing/demand_prep.py`)
- **Backward-looking lags & rolling stats:** `lag_1w`, `lag_2w`, `lag_4w`, `lag_8w`, `roll_mean_4w`, `roll_std_4w`, `roll_mean_8w` *(shifted by 1 week; zero leakage)*.
- **Calendar features:** `month`, `quarter`, `week_of_year`, `week_sin`, `week_cos`.
- **Categorical feature:** `category_name_en` (`OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)`).
- **Recursive forecasting:** Multi-step forecasts feed each step's **predicted** quantity back into lag/rolling features — never future actuals.

### 3. Phase 3 Champion Model Selection (3-Fold Rolling-Origin 4-Week Backtest)
- **Cutoffs:** `2018-05-28`, `2018-06-25`, `2018-07-23` (`74` categories × `4` weeks × `3` folds = **`888` observations**, `20,458` total actual units).

| Model | Overall MAE | Overall RMSE | Overall WAPE | Overall Bias | Top-20 Cat. WAPE (`n=240`) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Naive (last week) | `7.3041` | `15.2347` | `0.3170` | `-1.8806` | `0.2811` |
| Seasonal Naive (4w cycle) | `9.1689` | `19.5919` | `0.3980` | `-1.1171` | `0.3626` |
| Random Forest (`n=250, depth=14`) | `7.0203` | `15.5708` | `0.3047` | `-0.9607` | `0.2753` |
| LightGBM (`n=350, leaves=31`) | `7.0875` | `15.9231` | `0.3076` | `-1.5756` | `0.2806` |
| **XGBoost (Champion)** (`n=350, depth=5, lr=0.05, α=0.5, λ=2.0`) | **`6.8984`** | `15.6159` | **`0.2994`** | `-1.5025` | **`0.2718`** |

- **Empirical Residual Quantiles (`ml/artifacts/demand/residual_quantiles.json`):** Step 1 `q10=-5.456, q90=10.382`; Step 2 `q10=-9.109, q90=8.781`; Step 3 `q10=-3.675, q90=10.987`; Step 4 `q10=-8.091, q90=9.160`; beyond step 4 scaled by `√(step / 4)`.

### 4. Category-Level Performance Highlights (`ml/artifacts/demand/category_metrics.csv`)

| Category | Total Actual (12w) | Total Predicted | MAE | RMSE | WAPE | Bias |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `watches_gifts` *(best high-vol)* | `1,364` | `1,259.01` | `20.83` | `25.17` | **`0.1832`** | `-8.75` |
| `sports_leisure` | `1,300` | `1,356.66` | `22.15` | `26.61` | `0.2044` | `+4.72` |
| `computers_accessories` | `1,215` | `1,187.07` | `23.25` | `25.68` | `0.2296` | `-2.33` |
| `bed_bath_table` | `1,966` | `1,702.34` | `48.07` | `52.97` | `0.2934` | `-21.97` |
| `health_beauty` *(largest vol)* | `2,417` | `1,616.82` | `68.39` | `81.54` | `0.3396` | `-66.68` |
| `fashion_sport` *(intermittent)* | `1` | `2.44` | `0.24` | `0.29` | `2.8200` | `+0.12` |
| `security_and_services` / `cds_dvds_musicals` / `la_cuisine` | `0` | `2.50–2.94` | `0.21–0.25` | `0.23–0.26` | `None` *(0 actual)* | `+0.21–0.25` |

### 5. Expanded Offline Historical Backtest (`ml/training/run_demand_backtest.py`)

Precomputed across **7 complete cutoffs** (`4,810` category-week obs, `1,053` genuine zeros excluded from MAPE) using **strictly pre-cutoff training, preprocessing, and inner 4-week residual quantiles** (zero leakage verified by automated post-cutoff corruption test!). Artifacts (`78 KiB`) are shipped in Git for zero-retraining Render serving.

- **Pooled across all 7 cutoffs (`4,810` obs):** `WAPE = 37.67%` (Naive `38.08%`, `+0.41 pts`), `MAE = 8.95`, `RMSE = 19.89`, `MAPE (non-zero, n=3,757) = 81.69%`, `Bias = -0.70`, `80% PI Coverage = 67.13%`.

| Cutoff Date | Max Eval Weeks | Eval End | WAPE | Naive WAPE | Δ vs. Naive | 80% PI Cov. | Derived Score `100×(1−WAPE)` |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `2017-10-23` *(Black Friday unseen)* | 13 | `2018-01-22` | `44.60%` | `46.33%` | `+1.73 pts` | `61.8%` | `55.4` |
| `2018-01-29` | 13 | `2018-04-30` | `28.77%` | `26.14%` | **`−2.63 pts`** | `66.9%` | `71.2` |
| `2018-03-26` | 13 | `2018-06-25` | `23.30%` | `24.07%` | `+0.77 pts` | `67.9%` | `76.7` |
| `2018-05-21` | 13 | `2018-08-20` | `33.55%` | `38.29%` | `+4.74 pts` | `78.0%` | `66.5` |
| `2018-06-25` | 8 | `2018-08-20` | `32.02%` | `33.07%` | `+1.05 pts` | `64.9%` | `68.0` |
| `2018-07-23` | 4 | `2018-08-20` | `29.19%` | `30.07%` | `+0.88 pts` | `63.5%` | `70.8` |
| `2018-08-13` *(late-Aug taper)* | 1 | `2018-08-20` | `73.93%` | `77.62%` | `+3.69 pts` | `66.2%` | `26.1` |

> **Why `100 × (1 − WAPE)` is NOT guaranteed "accuracy":**
> It is strictly a **derived normalized score** for intuitive presentation:
> - `WAPE` is unbounded above `1.0` (so `100 × (1 − WAPE)` can be **negative** on sparse categories like `fashion_sport` where `WAPE = 2.82 → score = −182`).
> - It measures aggregate volume-weighted absolute error, **not** probability of an exact prediction or calibrated reliability.
> - Over- and under-predictions across categories mask each other if evaluated only at total aggregate level (`metric_scope` is therefore reported separately for panel vs. category vs. global reference).

### 6. Honest Demand Limitations
- **80% PI under-coverage (`67.1%` pooled vs. `80%` nominal):** Pre-cutoff 4-week residual quantiles understate uncertainty during regime shifts (Black Friday 2017, August 2018 taper).
- **Single-cycle seasonality:** Only 104 complete weeks (`< 2` full calendar years) exist; Black Friday appears once.
- **No exogenous drivers:** Promotions, price discounts, holidays, and ad spend are absent.
- **Modest lift over naive baseline:** XGBoost improves 4-week WAPE from `31.70%` → `29.94%` (`1.76 pts`) and pooled multi-cutoff WAPE from `38.08%` → `37.67%` (`0.41 pts`), even trailing naive slightly on `2018-01-29`.
