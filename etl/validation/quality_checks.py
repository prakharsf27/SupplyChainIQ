from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from etl.config import DATA_BRONZE_DIR, DATA_GOLD_DIR, DATA_SILVER_DIR

logger = logging.getLogger("supplychainiq.etl.quality")

FORBIDDEN_DELIVERY_LEAK_COLS = {
    "delivered_customer_ts",
    "delivered_carrier_ts",
    "order_delivered_customer_date",
    "order_delivered_carrier_date",
    "delivery_days",
    "delay_days",
    "review_score",
    "avg_review_score",
}


@dataclass
class QualityCheckResult:
    check_name: str
    category: str
    table: str
    passed: bool
    details: str
    failed_count: int = 0


def run_data_quality_checks(
    bronze_dir: Path = DATA_BRONZE_DIR,
    silver_dir: Path = DATA_SILVER_DIR,
    gold_dir: Path = DATA_GOLD_DIR,
) -> dict:
    """Execute automated data quality checks across Bronze, Silver, and Gold layers."""
    results: list[QualityCheckResult] = []

    customers = pd.read_parquet(silver_dir / "customers.parquet")
    sellers = pd.read_parquet(silver_dir / "sellers.parquet")
    products = pd.read_parquet(silver_dir / "products.parquet")
    orders = pd.read_parquet(silver_dir / "orders.parquet")
    items = pd.read_parquet(silver_dir / "order_items.parquet")
    payments = pd.read_parquet(silver_dir / "order_payments.parquet")
    reviews = pd.read_parquet(silver_dir / "order_reviews.parquet")
    ml_delivery = pd.read_parquet(gold_dir / "ml_features_delivery.parquet")
    shipment_analytics = pd.read_parquet(gold_dir / "shipment_analytics.parquet")
    weekly_demand = pd.read_parquet(gold_dir / "weekly_category_demand.parquet")

    # 1. Missing required fields
    required_checks: list[tuple[str, pd.DataFrame, list[str]]] = [
        ("customers", customers, ["customer_id", "customer_unique_id", "zip_code_prefix", "state"]),
        ("sellers", sellers, ["seller_id", "zip_code_prefix", "state"]),
        ("products", products, ["product_id", "category_name_en"]),
        ("orders", orders, ["order_id", "customer_id", "order_status", "purchase_ts"]),
        ("order_items", items, ["order_id", "order_item_id", "product_id", "seller_id", "price"]),
        ("order_payments", payments, ["order_id", "payment_sequential", "payment_value"]),
        ("order_reviews", reviews, ["review_id", "order_id", "review_score", "review_creation_ts"]),
    ]
    for tbl, df, cols in required_checks:
        null_total = int(df[cols].isna().sum().sum())
        results.append(
            QualityCheckResult(
                check_name=f"{tbl}_no_missing_required",
                category="missing_required_fields",
                table=tbl,
                passed=null_total == 0,
                details=f"Null count across {cols}: {null_total}",
                failed_count=null_total,
            )
        )

    # 2. Duplicate primary / business keys
    pk_checks: list[tuple[str, pd.DataFrame, list[str]]] = [
        ("customers", customers, ["customer_id"]),
        ("sellers", sellers, ["seller_id"]),
        ("products", products, ["product_id"]),
        ("orders", orders, ["order_id"]),
        ("order_items", items, ["order_id", "order_item_id"]),
        ("order_payments", payments, ["order_id", "payment_sequential"]),
        ("order_reviews", reviews, ["review_id", "order_id"]),
        ("shipment_analytics", shipment_analytics, ["order_id"]),
        ("weekly_category_demand", weekly_demand, ["week_start_date", "category_name_en"]),
    ]
    for tbl, df, keys in pk_checks:
        dups = int(df.duplicated(subset=keys).sum())
        results.append(
            QualityCheckResult(
                check_name=f"{tbl}_unique_pk",
                category="duplicate_keys",
                table=tbl,
                passed=dups == 0,
                details=f"Duplicate count on {keys}: {dups}",
                failed_count=dups,
            )
        )

    # 3. Invalid timestamps
    bad_purchase_ts = int(orders["purchase_ts"].isna().sum())
    bad_shipping_ts = int(items["shipping_limit_ts"].isna().sum())
    bad_review_ts = int(reviews["review_creation_ts"].isna().sum())
    total_bad_ts = bad_purchase_ts + bad_shipping_ts + bad_review_ts
    results.append(
        QualityCheckResult(
            check_name="valid_required_timestamps",
            category="invalid_timestamps",
            table="orders/order_items/order_reviews",
            passed=total_bad_ts == 0,
            details=(
                f"null purchase_ts={bad_purchase_ts}, "
                f"shipping_limit_ts={bad_shipping_ts}, review_creation_ts={bad_review_ts}"
            ),
            failed_count=total_bad_ts,
        )
    )

    # 4. Invalid numerical values
    neg_price = int((items["price"] < 0).sum())
    neg_freight = int((items["freight_value"] < 0).sum())
    neg_payment = int((payments["payment_value"] < 0).sum())
    bad_score = int((~reviews["review_score"].isin([1, 2, 3, 4, 5])).sum())
    total_bad_num = neg_price + neg_freight + neg_payment + bad_score
    results.append(
        QualityCheckResult(
            check_name="valid_numeric_ranges",
            category="invalid_numeric_values",
            table="order_items/order_payments/order_reviews",
            passed=total_bad_num == 0,
            details=(
                f"neg_price={neg_price}, neg_freight={neg_freight}, "
                f"neg_payment={neg_payment}, bad_review_score={bad_score}"
            ),
            failed_count=total_bad_num,
        )
    )

    # 5. Foreign key integrity
    fk_checks: list[tuple[str, pd.Series, set]] = [
        ("orders_fk_customers", orders["customer_id"], set(customers["customer_id"])),
        ("order_items_fk_orders", items["order_id"], set(orders["order_id"])),
        ("order_items_fk_products", items["product_id"], set(products["product_id"])),
        ("order_items_fk_sellers", items["seller_id"], set(sellers["seller_id"])),
        ("order_payments_fk_orders", payments["order_id"], set(orders["order_id"])),
        ("order_reviews_fk_orders", reviews["order_id"], set(orders["order_id"])),
    ]
    for name, series, valid_set in fk_checks:
        orphans = int((~series.isin(valid_set)).sum())
        results.append(
            QualityCheckResult(
                check_name=name,
                category="foreign_key_integrity",
                table=name.split("_fk_")[0],
                passed=orphans == 0,
                details=f"Orphan foreign key count: {orphans}",
                failed_count=orphans,
            )
        )

    # 6. Impossible delivery timelines
    deliv_before_purchase = int(
        (
            orders["delivered_customer_ts"].notna()
            & (orders["delivered_customer_ts"] < orders["purchase_ts"])
        ).sum()
    )
    deliv_before_carrier = int(
        (
            orders["delivered_customer_ts"].notna()
            & orders["delivered_carrier_ts"].notna()
            & (orders["delivered_customer_ts"] < orders["delivered_carrier_ts"])
        ).sum()
    )
    carrier_before_purchase = int(
        (
            orders["delivered_carrier_ts"].notna()
            & (orders["delivered_carrier_ts"] < orders["purchase_ts"])
        ).sum()
    )
    total_bad_tl = deliv_before_purchase + deliv_before_carrier + carrier_before_purchase
    results.append(
        QualityCheckResult(
            check_name="no_impossible_delivery_timelines",
            category="impossible_delivery_timelines",
            table="orders",
            passed=total_bad_tl == 0,
            details=(
                f"delivered<purchase={deliv_before_purchase}, "
                f"delivered<carrier={deliv_before_carrier}, carrier<purchase={carrier_before_purchase}"
            ),
            failed_count=total_bad_tl,
        )
    )

    # 7. Record count consistency (bronze == silver + quarantined [+ collapsed geo samples])
    silver_manifest_path = silver_dir / "silver_manifest.json"
    if silver_manifest_path.is_file() and (bronze_dir / "bronze_manifest.json").is_file():
        s_manifest = json.loads(silver_manifest_path.read_text(encoding="utf-8"))
        for tbl, meta in s_manifest["tables"].items():
            collapsed = int(meta.get("collapsed_duplicate_zip_samples", 0))
            expected = meta["silver_rows"] + meta["quarantined_rows"] + collapsed
            diff = abs(meta["bronze_rows"] - expected)
            results.append(
                QualityCheckResult(
                    check_name=f"{tbl}_row_count_reconciliation",
                    category="record_count_consistency",
                    table=tbl,
                    passed=diff == 0,
                    details=(
                        f"bronze={meta['bronze_rows']}, silver={meta['silver_rows']}, "
                        f"quarantined={meta['quarantined_rows']}, collapsed={collapsed}"
                    ),
                    failed_count=diff,
                )
            )

    # 8. ML Leakage guard check on Gold delivery feature table
    leaked_cols = sorted(set(ml_delivery.columns) & FORBIDDEN_DELIVERY_LEAK_COLS)
    results.append(
        QualityCheckResult(
            check_name="ml_features_delivery_no_post_delivery_leakage",
            category="ml_leakage_guard",
            table="ml_features_delivery",
            passed=len(leaked_cols) == 0,
            details=(
                "No forbidden post-delivery columns present"
                if not leaked_cols
                else f"Forbidden columns found: {leaked_cols}"
            ),
            failed_count=len(leaked_cols),
        )
    )

    passed_count = sum(1 for r in results if r.passed)
    failed_count = len(results) - passed_count
    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "overall_status": "PASSED" if failed_count == 0 else "FAILED",
        "total_checks": len(results),
        "passed_checks": passed_count,
        "failed_checks": failed_count,
        "checks": [asdict(r) for r in results],
    }
    gold_dir.mkdir(parents=True, exist_ok=True)
    (gold_dir / "data_quality_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    logger.info(
        "Data quality complete: %s (%d/%d passed)",
        report["overall_status"],
        passed_count,
        len(results),
    )
    return report
