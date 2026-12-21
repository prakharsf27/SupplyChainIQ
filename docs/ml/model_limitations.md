# SupplyChainIQ — Model Limitations & Future Improvements

## Delivery Delay Prediction Limitations

1. **Significant Temporal / Regime Shift:** Olist suffered a sharp delay surge in **Feb–Mar 2018** (`15.99%` / `21.36%`), followed by historically low delays in **Jun 2018** (`1.36%`) and a rebound in **Aug 2018** (`10.47%`). Models trained on historical purchase-time features alone cannot anticipate external carrier strikes or macroeconomic disruptions.
2. **Purchase-Month Dominance:** `num__purchase_month` was the #1 SHAP feature (`0.6139`), reflecting training-period seasonality/disruptions. Future iterations should replace raw ordinal month with cyclic encodings and add rolling 14-day/30-day **network-wide carrier delay rate** features.
3. **Unobserved Carrier & Warehouse Signals:** Olist provides no carrier identity, dispatch hub congestion, weather, or stockout status, bounding achievable pre-delivery PR-AUC (`0.1047` on test vs `0.0661` prevalence).
4. **Probability Calibration:** `scale_pos_weight=10.065` improves ranking and recall but shifts predicted probabilities away from raw empirical frequencies. Applying isotonic/Platt calibration on validation data is recommended before displaying probabilities as exact percentages.

## Demand Forecasting Limitations

1. **Weekly Category Granularity (Not Daily SKU):** Forecasts represent weekly totals per product category (`7d`=1w, `30d`=4w, `90d`=13w), not daily SKU-level forecasts.
2. **Short Operational History (< 2 Complete Years):** Only `104` complete weeks exist (with early late-2016 ramp-up), preventing reliable 52-week annual seasonal naive baselines (`seasonal_naive_4w` was evaluated instead).
3. **Growing-Business Negative Bias:** Top categories like `health_beauty` experienced rapid 2018 growth (`bias = -66.68` units across 12 weeks). Tree ensembles cannot extrapolate upward trends beyond training target maxima without explicit trend/growth features or hybrid ETS/Prophet trend decomposition.
4. **Sparse Tail Categories:** `9` of `74` categories have fewer than `20` non-zero weeks; specialized intermittent-demand methods (e.g., Croston / TSB) would better suit low-volume tails.
5. **Horizon Uncertainty Scaling:** Empirical residual quantiles cover steps `1..4` directly from backtesting; steps `5..13` widen heuristically by `√(step / 4)` and should be re-validated once longer histories exist.
6. **Minor LightGBM Warning:** Passing numpy arrays from `ColumnTransformer` to `LGBMRegressor` emitted harmless feature-name `UserWarning`s during backtesting (no impact on predictions).
7. **MLflow Logging Warning:** Registered models logged cleanly without `input_example`/`signature` inferred; adding signatures is a clean Phase 7 polish item.
