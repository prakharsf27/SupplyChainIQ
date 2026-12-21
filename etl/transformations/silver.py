from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from etl.config import (
    BRAZIL_LAT_MAX,
    BRAZIL_LAT_MIN,
    BRAZIL_LNG_MAX,
    BRAZIL_LNG_MIN,
    DATA_BRONZE_DIR,
    DATA_SILVER_DIR,
)

logger = logging.getLogger("supplychainiq.etl.silver")

META_COLS = ["_source_file", "_source_sha256", "_ingested_at"]


def _clean_text(series: pd.Series) -> pd.Series:
    cleaned = series.astype(str).str.strip()
    return cleaned.replace({"": np.nan, "nan": np.nan, "None": np.nan})


def _clean_zip(series: pd.Series) -> pd.Series:
    digits = series.astype(str).str.replace(r"\D", "", regex=True)
    return digits.where(digits.str.len() > 0, np.nan).apply(
        lambda v: v.zfill(5) if isinstance(v, str) else v
    )


def _clean_state(series: pd.Series) -> pd.Series:
    cleaned = _clean_text(series).str.upper()
    return cleaned


def _parse_utc_ts(series: pd.Series) -> pd.Series:
    cleaned = _clean_text(series)
    return pd.to_datetime(cleaned, errors="coerce", utc=True)


def _read_bronze(bronze_dir: Path, name: str) -> pd.DataFrame:
    df = pd.read_parquet(bronze_dir / f"{name}.parquet")
    return df.drop(columns=[c for c in META_COLS if c in df.columns])


def _append_quarantine(
    frames: list[pd.DataFrame],
    df: pd.DataFrame,
    mask: pd.Series,
    reason: str,
    quarantined_at: str,
) -> pd.DataFrame:
    if mask.any():
        bad = df.loc[mask].copy()
        bad["_quarantine_reason"] = reason
        bad["_quarantined_at"] = quarantined_at
        frames.append(bad)
        return df.loc[~mask].copy()
    return df


def _save_quarantine(
    quarantine_dir: Path,
    name: str,
    frames: list[pd.DataFrame],
) -> int:
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    out_path = quarantine_dir / f"{name}_quarantine.parquet"
    if frames:
        combined = pd.concat(frames, ignore_index=True)
        # Normalize object columns to strings so mixed invalid values serialize safely to Parquet.
        for col in combined.columns:
            if combined[col].dtype == "object":
                combined[col] = combined[col].astype(str)
        combined.to_parquet(out_path, index=False, engine="pyarrow")
        return int(len(combined))
    if out_path.is_file():
        out_path.unlink()
    return 0


def _deduplicate_keep_last(
    df: pd.DataFrame,
    key_cols: list[str],
    quarantine_frames: list[pd.DataFrame],
    quarantined_at: str,
    reason: str = "duplicate_business_key",
) -> pd.DataFrame:
    dup_mask = df.duplicated(subset=key_cols, keep="last")
    return _append_quarantine(quarantine_frames, df, dup_mask, reason, quarantined_at)


def run_silver_transformation(
    bronze_dir: Path = DATA_BRONZE_DIR,
    silver_dir: Path = DATA_SILVER_DIR,
) -> dict:
    """Clean, normalize, deduplicate, validate FKs, and quarantine bad rows into Silver Parquet."""
    silver_dir.mkdir(parents=True, exist_ok=True)
    quarantine_dir = silver_dir / "quarantine"
    quarantined_at = datetime.now(UTC).isoformat()

    stats: dict[str, dict] = {}

    def record_stat(name: str, raw_count: int, clean_df: pd.DataFrame, q_frames: list[pd.DataFrame]) -> None:
        q_count = _save_quarantine(quarantine_dir, name, q_frames)
        out_path = silver_dir / f"{name}.parquet"
        clean_df.to_parquet(out_path, index=False, engine="pyarrow")
        stats[name] = {
            "bronze_rows": raw_count,
            "silver_rows": int(len(clean_df)),
            "quarantined_rows": q_count,
            "output_file": out_path.name,
        }
        logger.info(
            "Silver %s: %d bronze -> %d clean, %d quarantined",
            name,
            raw_count,
            len(clean_df),
            q_count,
        )

    # 1. Category translation
    raw_cat = _read_bronze(bronze_dir, "category_translation")
    cat_q: list[pd.DataFrame] = []
    cat = raw_cat.copy()
    cat["product_category_name"] = _clean_text(cat["product_category_name"]).str.lower()
    cat["product_category_name_english"] = _clean_text(
        cat["product_category_name_english"]
    ).str.lower()
    cat = _append_quarantine(
        cat_q,
        cat,
        cat["product_category_name"].isna() | cat["product_category_name_english"].isna(),
        "missing_required_translation",
        quarantined_at,
    )
    cat = _deduplicate_keep_last(cat, ["product_category_name"], cat_q, quarantined_at)
    cat_map = dict(zip(cat["product_category_name"], cat["product_category_name_english"], strict=False))
    record_stat("category_translation", len(raw_cat), cat, cat_q)

    # 2. Customers
    raw_cust = _read_bronze(bronze_dir, "customers")
    cust_q: list[pd.DataFrame] = []
    cust = pd.DataFrame(
        {
            "customer_id": _clean_text(raw_cust["customer_id"]),
            "customer_unique_id": _clean_text(raw_cust["customer_unique_id"]),
            "zip_code_prefix": _clean_zip(raw_cust["customer_zip_code_prefix"]),
            "city": _clean_text(raw_cust["customer_city"]).str.lower(),
            "state": _clean_state(raw_cust["customer_state"]),
        }
    )
    missing_cust = (
        cust["customer_id"].isna()
        | cust["customer_unique_id"].isna()
        | cust["zip_code_prefix"].isna()
        | cust["city"].isna()
        | cust["state"].isna()
        | (cust["state"].str.len() != 2)
    )
    cust = _append_quarantine(cust_q, cust, missing_cust, "missing_or_invalid_required_field", quarantined_at)
    cust = _deduplicate_keep_last(cust, ["customer_id"], cust_q, quarantined_at)
    valid_customer_ids = set(cust["customer_id"])
    record_stat("customers", len(raw_cust), cust, cust_q)

    # 3. Sellers
    raw_sellers = _read_bronze(bronze_dir, "sellers")
    sell_q: list[pd.DataFrame] = []
    sellers = pd.DataFrame(
        {
            "seller_id": _clean_text(raw_sellers["seller_id"]),
            "zip_code_prefix": _clean_zip(raw_sellers["seller_zip_code_prefix"]),
            "city": _clean_text(raw_sellers["seller_city"]).str.lower(),
            "state": _clean_state(raw_sellers["seller_state"]),
        }
    )
    missing_sell = (
        sellers["seller_id"].isna()
        | sellers["zip_code_prefix"].isna()
        | sellers["city"].isna()
        | sellers["state"].isna()
        | (sellers["state"].str.len() != 2)
    )
    sellers = _append_quarantine(sell_q, sellers, missing_sell, "missing_or_invalid_required_field", quarantined_at)
    sellers = _deduplicate_keep_last(sellers, ["seller_id"], sell_q, quarantined_at)
    valid_seller_ids = set(sellers["seller_id"])
    record_stat("sellers", len(raw_sellers), sellers, sell_q)

    # 4. Products (correct Olist 'lenght' typos, fill missing categories as 'unknown')
    raw_prod = _read_bronze(bronze_dir, "products")
    prod_q: list[pd.DataFrame] = []
    cat_pt = _clean_text(raw_prod["product_category_name"]).str.lower().fillna("unknown")
    products = pd.DataFrame(
        {
            "product_id": _clean_text(raw_prod["product_id"]),
            "category_name_pt": cat_pt,
            "category_name_en": cat_pt.map(cat_map).fillna(
                cat_pt.where(cat_pt == "unknown", cat_pt)
            ),
            "name_length": pd.to_numeric(_clean_text(raw_prod["product_name_lenght"]), errors="coerce"),
            "description_length": pd.to_numeric(
                _clean_text(raw_prod["product_description_lenght"]), errors="coerce"
            ),
            "photos_qty": pd.to_numeric(_clean_text(raw_prod["product_photos_qty"]), errors="coerce"),
            "weight_g": pd.to_numeric(_clean_text(raw_prod["product_weight_g"]), errors="coerce"),
            "length_cm": pd.to_numeric(_clean_text(raw_prod["product_length_cm"]), errors="coerce"),
            "height_cm": pd.to_numeric(_clean_text(raw_prod["product_height_cm"]), errors="coerce"),
            "width_cm": pd.to_numeric(_clean_text(raw_prod["product_width_cm"]), errors="coerce"),
        }
    )
    products = _append_quarantine(
        prod_q, products, products["product_id"].isna(), "missing_product_id", quarantined_at
    )
    neg_dim = (
        (products["weight_g"] < 0)
        | (products["length_cm"] < 0)
        | (products["height_cm"] < 0)
        | (products["width_cm"] < 0)
        | (products["photos_qty"] < 0)
    )
    products = _append_quarantine(prod_q, products, neg_dim, "negative_product_dimension", quarantined_at)
    products = _deduplicate_keep_last(products, ["product_id"], prod_q, quarantined_at)
    for col in ["name_length", "description_length", "photos_qty", "weight_g", "length_cm", "height_cm", "width_cm"]:
        products[col] = products[col].round().astype("Int64")
    valid_product_ids = set(products["product_id"])
    record_stat("products", len(raw_prod), products, prod_q)

    # 5. Geolocation -> validate coords, quarantine out-of-Brazil coords, aggregate to zip prefix centroids
    raw_geo = _read_bronze(bronze_dir, "geolocation")
    geo_q: list[pd.DataFrame] = []
    geo = pd.DataFrame(
        {
            "zip_code_prefix": _clean_zip(raw_geo["geolocation_zip_code_prefix"]),
            "lat": pd.to_numeric(_clean_text(raw_geo["geolocation_lat"]), errors="coerce"),
            "lng": pd.to_numeric(_clean_text(raw_geo["geolocation_lng"]), errors="coerce"),
            "city": _clean_text(raw_geo["geolocation_city"]).str.lower(),
            "state": _clean_state(raw_geo["geolocation_state"]),
        }
    )
    missing_geo = geo["zip_code_prefix"].isna() | geo["lat"].isna() | geo["lng"].isna() | geo["state"].isna()
    geo = _append_quarantine(geo_q, geo, missing_geo, "missing_required_geo_field", quarantined_at)
    oob_geo = (
        (geo["lat"] < BRAZIL_LAT_MIN)
        | (geo["lat"] > BRAZIL_LAT_MAX)
        | (geo["lng"] < BRAZIL_LNG_MIN)
        | (geo["lng"] > BRAZIL_LNG_MAX)
    )
    geo = _append_quarantine(geo_q, geo, oob_geo, "coordinates_outside_brazil_bounds", quarantined_at)
    geo_agg = (
        geo.groupby("zip_code_prefix", as_index=False)
        .agg(
            lat=("lat", "median"),
            lng=("lng", "median"),
            city=("city", "first"),
            state=("state", "first"),
            sample_count=("lat", "count"),
        )
    )
    # Track collapsed duplicate coordinate samples cleanly in stats metadata (not treated as bad rows).
    collapsed_geo_samples = int(len(geo) - len(geo_agg))
    record_stat("geolocation_zip", len(raw_geo), geo_agg, geo_q)
    stats["geolocation_zip"]["collapsed_duplicate_zip_samples"] = collapsed_geo_samples

    # 6. Orders
    raw_orders = _read_bronze(bronze_dir, "orders")
    ord_q: list[pd.DataFrame] = []
    orders = pd.DataFrame(
        {
            "order_id": _clean_text(raw_orders["order_id"]),
            "customer_id": _clean_text(raw_orders["customer_id"]),
            "order_status": _clean_text(raw_orders["order_status"]).str.lower(),
            "purchase_ts": _parse_utc_ts(raw_orders["order_purchase_timestamp"]),
            "approved_at": _parse_utc_ts(raw_orders["order_approved_at"]),
            "delivered_carrier_ts": _parse_utc_ts(raw_orders["order_delivered_carrier_date"]),
            "delivered_customer_ts": _parse_utc_ts(raw_orders["order_delivered_customer_date"]),
            "estimated_delivery_ts": _parse_utc_ts(raw_orders["order_estimated_delivery_date"]),
        }
    )
    req_ord_bad = (
        orders["order_id"].isna()
        | orders["customer_id"].isna()
        | orders["order_status"].isna()
        | orders["purchase_ts"].isna()
    )
    orders = _append_quarantine(ord_q, orders, req_ord_bad, "missing_required_order_field", quarantined_at)
    orders = _deduplicate_keep_last(orders, ["order_id"], ord_q, quarantined_at)
    orphan_cust = ~orders["customer_id"].isin(valid_customer_ids)
    orders = _append_quarantine(ord_q, orders, orphan_cust, "fk_missing_customer_id", quarantined_at)

    # Check impossible delivery timelines transparently
    impossible_deliv_purchase = (
        orders["delivered_customer_ts"].notna()
        & (orders["delivered_customer_ts"] < orders["purchase_ts"])
    )
    orders = _append_quarantine(
        ord_q, orders, impossible_deliv_purchase, "delivered_before_purchase", quarantined_at
    )
    impossible_deliv_carrier = (
        orders["delivered_customer_ts"].notna()
        & orders["delivered_carrier_ts"].notna()
        & (orders["delivered_customer_ts"] < orders["delivered_carrier_ts"])
    )
    orders = _append_quarantine(
        ord_q, orders, impossible_deliv_carrier, "delivered_customer_before_carrier", quarantined_at
    )
    impossible_carrier_purchase = (
        orders["delivered_carrier_ts"].notna()
        & (orders["delivered_carrier_ts"] < orders["purchase_ts"])
    )
    orders = _append_quarantine(
        ord_q, orders, impossible_carrier_purchase, "delivered_carrier_before_purchase", quarantined_at
    )
    valid_order_ids = set(orders["order_id"])
    record_stat("orders", len(raw_orders), orders, ord_q)

    # 7. Order Items
    raw_items = _read_bronze(bronze_dir, "order_items")
    item_q: list[pd.DataFrame] = []
    items = pd.DataFrame(
        {
            "order_id": _clean_text(raw_items["order_id"]),
            "order_item_id": pd.to_numeric(_clean_text(raw_items["order_item_id"]), errors="coerce"),
            "product_id": _clean_text(raw_items["product_id"]),
            "seller_id": _clean_text(raw_items["seller_id"]),
            "shipping_limit_ts": _parse_utc_ts(raw_items["shipping_limit_date"]),
            "price": pd.to_numeric(_clean_text(raw_items["price"]), errors="coerce"),
            "freight_value": pd.to_numeric(_clean_text(raw_items["freight_value"]), errors="coerce"),
        }
    )
    bad_item = (
        items["order_id"].isna()
        | items["order_item_id"].isna()
        | (items["order_item_id"] < 1)
        | items["product_id"].isna()
        | items["seller_id"].isna()
        | items["shipping_limit_ts"].isna()
        | items["price"].isna()
        | (items["price"] < 0)
        | items["freight_value"].isna()
        | (items["freight_value"] < 0)
    )
    items = _append_quarantine(item_q, items, bad_item, "missing_or_invalid_item_field", quarantined_at)
    items["order_item_id"] = items["order_item_id"].astype(int)
    items = _deduplicate_keep_last(items, ["order_id", "order_item_id"], item_q, quarantined_at)
    items = _append_quarantine(
        item_q, items, ~items["order_id"].isin(valid_order_ids), "fk_missing_order_id", quarantined_at
    )
    items = _append_quarantine(
        item_q, items, ~items["product_id"].isin(valid_product_ids), "fk_missing_product_id", quarantined_at
    )
    items = _append_quarantine(
        item_q, items, ~items["seller_id"].isin(valid_seller_ids), "fk_missing_seller_id", quarantined_at
    )
    items["price"] = items["price"].round(2)
    items["freight_value"] = items["freight_value"].round(2)
    record_stat("order_items", len(raw_items), items, item_q)

    # 8. Order Payments
    raw_pay = _read_bronze(bronze_dir, "order_payments")
    pay_q: list[pd.DataFrame] = []
    payments = pd.DataFrame(
        {
            "order_id": _clean_text(raw_pay["order_id"]),
            "payment_sequential": pd.to_numeric(
                _clean_text(raw_pay["payment_sequential"]), errors="coerce"
            ),
            "payment_type": _clean_text(raw_pay["payment_type"]).str.lower(),
            "payment_installments": pd.to_numeric(
                _clean_text(raw_pay["payment_installments"]), errors="coerce"
            ),
            "payment_value": pd.to_numeric(_clean_text(raw_pay["payment_value"]), errors="coerce"),
        }
    )
    bad_pay = (
        payments["order_id"].isna()
        | payments["payment_sequential"].isna()
        | payments["payment_type"].isna()
        | payments["payment_installments"].isna()
        | (payments["payment_installments"] < 0)
        | payments["payment_value"].isna()
        | (payments["payment_value"] < 0)
    )
    payments = _append_quarantine(pay_q, payments, bad_pay, "missing_or_invalid_payment_field", quarantined_at)
    payments["payment_sequential"] = payments["payment_sequential"].astype(int)
    payments["payment_installments"] = payments["payment_installments"].astype(int)
    payments["payment_value"] = payments["payment_value"].round(2)
    payments = _deduplicate_keep_last(
        payments, ["order_id", "payment_sequential"], pay_q, quarantined_at
    )
    payments = _append_quarantine(
        pay_q, payments, ~payments["order_id"].isin(valid_order_ids), "fk_missing_order_id", quarantined_at
    )
    record_stat("order_payments", len(raw_pay), payments, pay_q)

    # 9. Order Reviews (business key: review_id + order_id, keep latest answer timestamp)
    raw_rev = _read_bronze(bronze_dir, "order_reviews")
    rev_q: list[pd.DataFrame] = []
    reviews = pd.DataFrame(
        {
            "review_id": _clean_text(raw_rev["review_id"]),
            "order_id": _clean_text(raw_rev["order_id"]),
            "review_score": pd.to_numeric(_clean_text(raw_rev["review_score"]), errors="coerce"),
            "review_comment_title": _clean_text(raw_rev["review_comment_title"]),
            "review_comment_message": _clean_text(raw_rev["review_comment_message"]),
            "review_creation_ts": _parse_utc_ts(raw_rev["review_creation_date"]),
            "review_answer_ts": _parse_utc_ts(raw_rev["review_answer_timestamp"]),
        }
    )
    bad_rev = (
        reviews["review_id"].isna()
        | reviews["order_id"].isna()
        | reviews["review_score"].isna()
        | (~reviews["review_score"].isin([1, 2, 3, 4, 5]))
        | reviews["review_creation_ts"].isna()
    )
    reviews = _append_quarantine(rev_q, reviews, bad_rev, "missing_or_invalid_review_field", quarantined_at)
    reviews["review_score"] = reviews["review_score"].astype(int)
    reviews = reviews.sort_values("review_answer_ts", na_position="first")
    reviews = _deduplicate_keep_last(reviews, ["review_id", "order_id"], rev_q, quarantined_at)
    reviews = _append_quarantine(
        rev_q, reviews, ~reviews["order_id"].isin(valid_order_ids), "fk_missing_order_id", quarantined_at
    )
    record_stat("order_reviews", len(raw_rev), reviews, rev_q)

    summary = {
        "layer": "silver",
        "generated_at": quarantined_at,
        "tables": stats,
        "total_bronze_rows": sum(t["bronze_rows"] for t in stats.values()),
        "total_silver_rows": sum(t["silver_rows"] for t in stats.values()),
        "total_quarantined_rows": sum(t["quarantined_rows"] for t in stats.values()),
    }
    (silver_dir / "silver_manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
