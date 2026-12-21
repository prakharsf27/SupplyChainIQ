from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from etl.config import DATA_GOLD_DIR, DATA_SILVER_DIR

logger = logging.getLogger("supplychainiq.etl.gold")


def _haversine_km(
    lat1: pd.Series, lon1: pd.Series, lat2: pd.Series, lon2: pd.Series
) -> pd.Series:
    r = 6371.0
    p1 = np.radians(lat1.astype(float))
    p2 = np.radians(lat2.astype(float))
    dp = np.radians(lat2.astype(float) - lat1.astype(float))
    dl = np.radians(lon2.astype(float) - lon1.astype(float))
    a = np.sin(dp / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
    c = 2.0 * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
    return pd.Series(r * c, index=lat1.index).round(2)


def _compute_prior_seller_stats(shipments: pd.DataFrame) -> pd.DataFrame:
    """Compute leak-free seller historical stats known strictly at each order's purchase_ts.

    An earlier order's delay outcome only enters a seller's history once its
    `delivered_customer_ts` is strictly earlier than the current order's `purchase_ts`.
    """
    delivered = shipments.loc[
        shipments["delivered_customer_ts"].notna()
        & shipments["is_delayed"].notna()
        & shipments["primary_seller_id"].notna(),
        ["order_id", "primary_seller_id", "purchase_ts", "delivered_customer_ts", "is_delayed"],
    ].copy()
    delivered["is_delayed_int"] = delivered["is_delayed"].astype(int)

    # Build cumulative completed deliveries keyed by delivered_customer_ts per seller.
    outcomes = delivered.sort_values(
        ["primary_seller_id", "delivered_customer_ts", "order_id"]
    ).copy()
    outcomes["cum_delivered"] = outcomes.groupby("primary_seller_id").cumcount() + 1
    outcomes["cum_delayed"] = outcomes.groupby("primary_seller_id")["is_delayed_int"].cumsum()
    outcomes = outcomes[
        ["primary_seller_id", "delivered_customer_ts", "cum_delivered", "cum_delayed"]
    ].sort_values("delivered_customer_ts")

    left = shipments[["order_id", "primary_seller_id", "purchase_ts"]].copy()
    left = left.loc[left["primary_seller_id"].notna()].sort_values("purchase_ts")

    merged = pd.merge_asof(
        left,
        outcomes,
        left_on="purchase_ts",
        right_on="delivered_customer_ts",
        by="primary_seller_id",
        direction="backward",
        allow_exact_matches=False,
    )
    merged["seller_prior_delivered_count"] = merged["cum_delivered"].fillna(0).astype(int)
    merged["seller_prior_delayed_count"] = merged["cum_delayed"].fillna(0).astype(int)
    merged["seller_prior_delay_rate"] = np.where(
        merged["seller_prior_delivered_count"] > 0,
        (merged["seller_prior_delayed_count"] / merged["seller_prior_delivered_count"]).round(4),
        np.nan,
    )
    return merged[
        [
            "order_id",
            "seller_prior_delivered_count",
            "seller_prior_delayed_count",
            "seller_prior_delay_rate",
        ]
    ]


def _build_weekly_demand_features(weekly: pd.DataFrame) -> pd.DataFrame:
    """Create a complete weekly grid per category with strictly backward-looking lags."""
    if weekly.empty:
        return pd.DataFrame()

    wk = weekly.copy()
    wk["week_start_date"] = pd.to_datetime(wk["week_start_date"])
    min_week = wk["week_start_date"].min()
    max_week = wk["week_start_date"].max()
    all_weeks = pd.date_range(min_week, max_week, freq="7D")
    categories = sorted(wk["category_name_en"].unique())

    grid = pd.MultiIndex.from_product(
        [categories, all_weeks], names=["category_name_en", "week_start_date"]
    ).to_frame(index=False)

    merged = grid.merge(
        wk[["category_name_en", "week_start_date", "item_quantity", "order_count", "gross_revenue"]],
        on=["category_name_en", "week_start_date"],
        how="left",
    )
    merged["item_quantity"] = merged["item_quantity"].fillna(0).astype(int)
    merged["order_count"] = merged["order_count"].fillna(0).astype(int)
    merged["gross_revenue"] = merged["gross_revenue"].fillna(0.0).round(2)
    merged = merged.sort_values(["category_name_en", "week_start_date"]).reset_index(drop=True)

    grp = merged.groupby("category_name_en")["item_quantity"]
    for lag in (1, 2, 4, 8):
        merged[f"lag_{lag}w"] = grp.shift(lag)

    shifted = grp.shift(1)
    merged["roll_mean_4w"] = shifted.groupby(merged["category_name_en"]).transform(
        lambda s: s.rolling(4, min_periods=1).mean()
    )
    merged["roll_std_4w"] = shifted.groupby(merged["category_name_en"]).transform(
        lambda s: s.rolling(4, min_periods=2).std()
    )
    merged["roll_mean_8w"] = shifted.groupby(merged["category_name_en"]).transform(
        lambda s: s.rolling(8, min_periods=1).mean()
    )

    iso_cal = merged["week_start_date"].dt.isocalendar()
    merged["year"] = merged["week_start_date"].dt.year.astype(int)
    merged["month"] = merged["week_start_date"].dt.month.astype(int)
    merged["quarter"] = merged["week_start_date"].dt.quarter.astype(int)
    merged["week_of_year"] = iso_cal["week"].astype(int)
    merged["week_sin"] = np.sin(2 * np.pi * merged["week_of_year"] / 52.0).round(6)
    merged["week_cos"] = np.cos(2 * np.pi * merged["week_of_year"] / 52.0).round(6)
    merged["week_start_date"] = merged["week_start_date"].dt.date

    return merged


def run_gold_transformation(
    silver_dir: Path = DATA_SILVER_DIR,
    gold_dir: Path = DATA_GOLD_DIR,
) -> dict:
    """Build analytics-ready Gold fact/dimension, KPI aggregate, and ML feature Parquet tables."""
    gold_dir.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(UTC).isoformat()

    customers = pd.read_parquet(silver_dir / "customers.parquet")
    sellers = pd.read_parquet(silver_dir / "sellers.parquet")
    products = pd.read_parquet(silver_dir / "products.parquet")
    geo = pd.read_parquet(silver_dir / "geolocation_zip.parquet")
    orders = pd.read_parquet(silver_dir / "orders.parquet")
    items = pd.read_parquet(silver_dir / "order_items.parquet")
    payments = pd.read_parquet(silver_dir / "order_payments.parquet")
    reviews = pd.read_parquet(silver_dir / "order_reviews.parquet")

    tables_summary: dict[str, int] = {}

    def save_gold(name: str, df: pd.DataFrame) -> None:
        out_path = gold_dir / f"{name}.parquet"
        df.to_parquet(out_path, index=False, engine="pyarrow")
        tables_summary[name] = int(len(df))
        logger.info("Gold saved %s (%d rows)", out_path.name, len(df))

    # Dimensions & core facts
    save_gold("dim_customers", customers)
    save_gold("dim_products", products)
    save_gold("dim_sellers", sellers)
    save_gold("dim_geolocation", geo)
    save_gold("fact_orders", orders)
    save_gold("fact_order_items", items)
    save_gold("fact_order_payments", payments)
    save_gold("fact_order_reviews", reviews)

    # Enrich items with product, seller, and order metadata
    items_enriched = (
        items.merge(
            products[
                ["product_id", "category_name_en", "weight_g", "length_cm", "height_cm", "width_cm", "photos_qty"]
            ],
            on="product_id",
            how="left",
        )
        .merge(sellers[["seller_id", "state", "zip_code_prefix"]], on="seller_id", how="left")
        .rename(columns={"state": "seller_state", "zip_code_prefix": "seller_zip_code_prefix"})
    )
    items_enriched["volume_cm3"] = (
        items_enriched["length_cm"].astype("Float64")
        * items_enriched["height_cm"].astype("Float64")
        * items_enriched["width_cm"].astype("Float64")
    )

    # Primary item (order_item_id == 1) per order for primary seller/category attributes
    primary_item = (
        items_enriched.sort_values(["order_id", "order_item_id"])
        .groupby("order_id", as_index=False)
        .first()[["order_id", "seller_id", "seller_state", "seller_zip_code_prefix", "category_name_en"]]
        .rename(
            columns={
                "seller_id": "primary_seller_id",
                "seller_state": "primary_seller_state",
                "seller_zip_code_prefix": "primary_seller_zip",
                "category_name_en": "primary_category_en",
            }
        )
    )

    # Order-level item aggregates
    item_aggs = items_enriched.groupby("order_id", as_index=False).agg(
        item_count=("order_item_id", "count"),
        distinct_sellers=("seller_id", "nunique"),
        distinct_products=("product_id", "nunique"),
        total_price=("price", "sum"),
        total_freight_value=("freight_value", "sum"),
        total_weight_g=("weight_g", "sum"),
        total_volume_cm3=("volume_cm3", "sum"),
        avg_photos_qty=("photos_qty", "mean"),
    )
    item_aggs["total_order_value"] = (item_aggs["total_price"] + item_aggs["total_freight_value"]).round(2)
    item_aggs["total_price"] = item_aggs["total_price"].round(2)
    item_aggs["total_freight_value"] = item_aggs["total_freight_value"].round(2)

    # Order-level review aggregates
    rev_aggs = reviews.groupby("order_id", as_index=False).agg(
        avg_review_score=("review_score", "mean")
    )
    rev_aggs["avg_review_score"] = rev_aggs["avg_review_score"].round(2)

    # Order-level payment aggregates
    primary_pay = (
        payments.sort_values(["order_id", "payment_value"], ascending=[True, False])
        .groupby("order_id", as_index=False)
        .first()[["order_id", "payment_type"]]
        .rename(columns={"payment_type": "primary_payment_type"})
    )
    pay_aggs = payments.groupby("order_id", as_index=False).agg(
        payment_value_total=("payment_value", "sum"),
        max_installments=("payment_installments", "max"),
    ).merge(primary_pay, on="order_id", how="left")
    pay_aggs["payment_value_total"] = pay_aggs["payment_value_total"].round(2)

    # Shipment Analytics (delivery performance fact table)
    ship_full = (
        orders.merge(
            customers[["customer_id", "state", "zip_code_prefix"]].rename(
                columns={"state": "customer_state", "zip_code_prefix": "customer_zip"}
            ),
            on="customer_id",
            how="left",
        )
        .merge(primary_item, on="order_id", how="left")
        .merge(item_aggs, on="order_id", how="left")
        .merge(rev_aggs, on="order_id", how="left")
        .merge(pay_aggs, on="order_id", how="left")
    )
    ship_full["primary_category_en"] = ship_full["primary_category_en"].fillna("unknown")
    ship_full["item_count"] = ship_full["item_count"].fillna(0).astype(int)
    ship_full["total_order_value"] = ship_full["total_order_value"].fillna(0.0).round(2)
    ship_full["total_freight_value"] = ship_full["total_freight_value"].fillna(0.0).round(2)

    ship_full["delivery_days"] = (
        (ship_full["delivered_customer_ts"] - ship_full["purchase_ts"]).dt.total_seconds() / 86400.0
    ).round(2)
    ship_full["estimated_days"] = (
        (ship_full["estimated_delivery_ts"] - ship_full["purchase_ts"]).dt.total_seconds() / 86400.0
    ).round(2)
    ship_full["delay_days"] = (
        (ship_full["delivered_customer_ts"] - ship_full["estimated_delivery_ts"]).dt.total_seconds()
        / 86400.0
    ).round(2)
    ship_full["is_delayed"] = np.where(
        ship_full["delivered_customer_ts"].notna() & ship_full["estimated_delivery_ts"].notna(),
        ship_full["delivered_customer_ts"] > ship_full["estimated_delivery_ts"],
        pd.NA,
    )
    ship_full["is_delayed"] = ship_full["is_delayed"].astype("boolean")

    shipment_analytics = ship_full[
        [
            "order_id",
            "customer_id",
            "customer_state",
            "primary_seller_state",
            "primary_category_en",
            "order_status",
            "purchase_ts",
            "delivered_customer_ts",
            "estimated_delivery_ts",
            "delivery_days",
            "estimated_days",
            "delay_days",
            "is_delayed",
            "item_count",
            "total_order_value",
            "total_freight_value",
            "avg_review_score",
        ]
    ].copy()
    save_gold("shipment_analytics", shipment_analytics)

    # Weekly Product Category Demand
    items_with_order = items_enriched.merge(
        orders[["order_id", "purchase_ts", "order_status"]], on="order_id", how="inner"
    )
    valid_demand = items_with_order.loc[
        ~items_with_order["order_status"].isin(["canceled", "unavailable"])
    ].copy()
    purchase_dt = valid_demand["purchase_ts"].dt.tz_convert("UTC").dt.tz_localize(None)
    valid_demand["week_start_date"] = (
        purchase_dt - pd.to_timedelta(purchase_dt.dt.weekday, unit="D")
    ).dt.date
    valid_demand["category_name_en"] = valid_demand["category_name_en"].fillna("unknown")

    weekly_demand = (
        valid_demand.groupby(["week_start_date", "category_name_en"], as_index=False)
        .agg(
            order_count=("order_id", "nunique"),
            item_quantity=("order_item_id", "count"),
            gross_revenue=("price", "sum"),
            total_freight=("freight_value", "sum"),
            avg_item_price=("price", "mean"),
        )
        .sort_values(["week_start_date", "category_name_en"])
        .reset_index(drop=True)
    )
    for col in ["gross_revenue", "total_freight", "avg_item_price"]:
        weekly_demand[col] = weekly_demand[col].round(2)
    save_gold("weekly_category_demand", weekly_demand)

    # Seller Performance Daily (marketplace seller × purchase date)
    seller_orders = (
        items[["order_id", "seller_id", "price"]]
        .groupby(["order_id", "seller_id"], as_index=False)
        .agg(seller_order_sales=("price", "sum"))
        .merge(sellers[["seller_id", "state"]].rename(columns={"state": "seller_state"}), on="seller_id", how="left")
        .merge(
            shipment_analytics[
                ["order_id", "order_status", "purchase_ts", "delivery_days", "is_delayed", "avg_review_score"]
            ],
            on="order_id",
            how="inner",
        )
    )
    seller_orders["metric_date"] = seller_orders["purchase_ts"].dt.tz_convert("UTC").dt.date
    seller_orders["is_delivered"] = (seller_orders["order_status"] == "delivered").astype(int)
    seller_orders["is_cancelled"] = (seller_orders["order_status"] == "canceled").astype(int)
    seller_orders["is_delayed_int"] = seller_orders["is_delayed"].fillna(False).astype(int)

    seller_daily = (
        seller_orders.groupby(["seller_id", "metric_date", "seller_state"], as_index=False)
        .agg(
            total_orders=("order_id", "nunique"),
            delivered_orders=("is_delivered", "sum"),
            delayed_orders=("is_delayed_int", "sum"),
            cancelled_orders=("is_cancelled", "sum"),
            gross_sales=("seller_order_sales", "sum"),
            avg_delivery_days=("delivery_days", "mean"),
            avg_review_score=("avg_review_score", "mean"),
        )
        .sort_values(["metric_date", "seller_id"])
        .reset_index(drop=True)
    )
    seller_daily["gross_sales"] = seller_daily["gross_sales"].round(2)
    seller_daily["avg_delivery_days"] = seller_daily["avg_delivery_days"].round(2)
    seller_daily["avg_review_score"] = seller_daily["avg_review_score"].round(2)

    # Transparent reliability score (0-100):
    # 45% on-time rate (delivered & not delayed), 30% review score (scaled 1-5 -> 0-100),
    # 25% non-cancellation rate. When delivered/review missing, weights gracefully fallback.
    on_time_rate = np.where(
        seller_daily["delivered_orders"] > 0,
        (seller_daily["delivered_orders"] - seller_daily["delayed_orders"])
        / seller_daily["delivered_orders"],
        np.nan,
    )
    non_cancel_rate = np.where(
        seller_daily["total_orders"] > 0,
        (seller_daily["total_orders"] - seller_daily["cancelled_orders"])
        / seller_daily["total_orders"],
        np.nan,
    )
    review_norm = (seller_daily["avg_review_score"] - 1.0) / 4.0

    # Weighted average over available components
    w_ot = np.where(~np.isnan(on_time_rate), 0.45, 0.0)
    w_rev = np.where(review_norm.notna(), 0.30, 0.0)
    w_nc = np.where(~np.isnan(non_cancel_rate), 0.25, 0.0)
    w_sum = w_ot + w_rev + w_nc
    raw_score = (
        np.nan_to_num(on_time_rate, nan=0.0) * w_ot
        + np.nan_to_num(review_norm.to_numpy(dtype=float), nan=0.0) * w_rev
        + np.nan_to_num(non_cancel_rate, nan=0.0) * w_nc
    )
    seller_daily["reliability_score"] = np.where(
        w_sum > 0, np.round((raw_score / w_sum) * 100.0, 2), np.nan
    )
    save_gold("seller_performance_daily", seller_daily)

    # ML-ready Delivery Delay Features (STRICTLY pre-delivery features + leak-free prior seller history)
    prior_seller = _compute_prior_seller_stats(ship_full)
    geo_coords = geo[["zip_code_prefix", "lat", "lng"]]
    ml_deliv = (
        ship_full.loc[
            (ship_full["order_status"] == "delivered")
            & ship_full["delivered_customer_ts"].notna()
            & ship_full["estimated_delivery_ts"].notna()
            & (ship_full["item_count"] > 0)
        ]
        .merge(prior_seller, on="order_id", how="left")
        .merge(
            geo_coords.rename(
                columns={"zip_code_prefix": "customer_zip", "lat": "cust_lat", "lng": "cust_lng"}
            ),
            on="customer_zip",
            how="left",
        )
        .merge(
            geo_coords.rename(
                columns={
                    "zip_code_prefix": "primary_seller_zip",
                    "lat": "sell_lat",
                    "lng": "sell_lng",
                }
            ),
            on="primary_seller_zip",
            how="left",
        )
        .copy()
    )
    ml_deliv["haversine_distance_km"] = _haversine_km(
        ml_deliv["cust_lat"], ml_deliv["cust_lng"], ml_deliv["sell_lat"], ml_deliv["sell_lng"]
    )
    ml_deliv["purchase_year"] = ml_deliv["purchase_ts"].dt.year.astype(int)
    ml_deliv["purchase_month"] = ml_deliv["purchase_ts"].dt.month.astype(int)
    ml_deliv["purchase_dayofweek"] = ml_deliv["purchase_ts"].dt.dayofweek.astype(int)
    ml_deliv["purchase_hour"] = ml_deliv["purchase_ts"].dt.hour.astype(int)
    ml_deliv["purchase_quarter"] = ml_deliv["purchase_ts"].dt.quarter.astype(int)
    ml_deliv["purchase_is_weekend"] = (ml_deliv["purchase_dayofweek"] >= 5).astype(int)
    ml_deliv["is_same_state"] = (
        ml_deliv["customer_state"] == ml_deliv["primary_seller_state"]
    ).astype(int)
    ml_deliv["freight_ratio"] = np.where(
        ml_deliv["total_price"] > 0,
        (ml_deliv["total_freight_value"] / ml_deliv["total_price"]).round(4),
        np.nan,
    )
    ml_deliv["is_delayed"] = ml_deliv["is_delayed"].astype(int)

    ml_delivery_cols = [
        "order_id",
        "purchase_ts",
        "purchase_year",
        "purchase_month",
        "purchase_quarter",
        "purchase_dayofweek",
        "purchase_hour",
        "purchase_is_weekend",
        "primary_category_en",
        "customer_state",
        "primary_seller_state",
        "is_same_state",
        "haversine_distance_km",
        "item_count",
        "distinct_sellers",
        "distinct_products",
        "total_price",
        "total_freight_value",
        "freight_ratio",
        "total_weight_g",
        "total_volume_cm3",
        "avg_photos_qty",
        "payment_value_total",
        "max_installments",
        "primary_payment_type",
        "estimated_days",
        "seller_prior_delivered_count",
        "seller_prior_delayed_count",
        "seller_prior_delay_rate",
        "is_delayed",
    ]
    ml_delivery_df = (
        ml_deliv[ml_delivery_cols].sort_values("purchase_ts").reset_index(drop=True)
    )
    save_gold("ml_features_delivery", ml_delivery_df)

    # ML-ready Demand Forecasting Features
    ml_demand_df = _build_weekly_demand_features(weekly_demand)
    save_gold("ml_features_demand", ml_demand_df)

    manifest = {
        "layer": "gold",
        "generated_at": generated_at,
        "tables": tables_summary,
        "table_count": len(tables_summary),
    }
    (gold_dir / "gold_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
