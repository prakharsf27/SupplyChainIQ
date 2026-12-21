# SupplyChainIQ — Feature Engineering Documentation

## 1. Delivery Delay Prediction Features (`28` Inputs → `141` Encoded)

| Group | Features | Notes / Null Handling |
| --- | --- | --- |
| Purchase Calendar | `purchase_month`, `purchase_quarter`, `purchase_dayofweek`, `purchase_hour`, `purchase_is_weekend` | `purchase_year` excluded to prevent tree/linear extrapolation issues |
| Route & Geography | `customer_state`, `primary_seller_state`, `is_same_state`, `haversine_distance_km`, `is_geo_missing` | `479` unmatched zip prefixes flagged via `is_geo_missing` + train median imputed |
| Order & Basket | `item_count`, `distinct_sellers`, `distinct_products`, `total_price`, `total_freight_value`, `freight_ratio` | Known strictly at purchase time |
| Product Physicals | `total_weight_g`, `total_volume_cm3`, `avg_photos_qty`, `primary_category_en` | `1,331` missing `avg_photos_qty` imputed with train median |
| Payment Terms | `payment_value_total`, `max_installments`, `primary_payment_type` | `1` missing payment row imputed cleanly |
| SLA Target | `estimated_days` | `(estimated_delivery_ts - purchase_ts)` in days |
| Leak-Free Seller History | `seller_prior_delivered_count`, `seller_prior_delayed_count`, `seller_prior_delay_rate`, `is_cold_start_seller` | Strict event-time `merge_asof` where prior `delivered_customer_ts < current.purchase_ts`; `5,261` cold-start orders flagged + train median imputed |

**Strictly Excluded Post-Delivery Columns:** `delivered_customer_ts`, `delivered_carrier_ts`, `delivery_days`, `delay_days`, `review_score`, `avg_review_score`, `order_status`, `is_delayed` (guarded by `ml/features/leakage_checks.py`).

## 2. Weekly Category Demand Features (`13` Inputs)

| Group | Features | Notes |
| --- | --- | --- |
| Autoregressive Lags | `lag_1w`, `lag_2w`, `lag_4w`, `lag_8w` | Recomputed recursively inside multi-step horizons |
| Rolling Statistics | `roll_mean_4w`, `roll_std_4w`, `roll_mean_8w` | Computed strictly on `shift(1)` series |
| Calendar & Seasonality | `month`, `quarter`, `week_of_year`, `week_sin`, `week_cos` | Cyclic encoding captures annual position smoothly |
| Entity | `category_name_en` | `OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)` |
