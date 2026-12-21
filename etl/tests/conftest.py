"""Shared pytest fixtures for synthetic Olist datasets."""

from pathlib import Path

import pandas as pd
import pytest


@pytest.fixture
def synthetic_raw_dir(tmp_path: Path) -> Path:
    raw = tmp_path / "raw"
    raw.mkdir()

    pd.DataFrame(
        [
            {"customer_id": "c1", "customer_unique_id": "u1", "customer_zip_code_prefix": "01037", "customer_city": "sao paulo", "customer_state": "sp"},
            {"customer_id": "c2", "customer_unique_id": "u2", "customer_zip_code_prefix": "20040", "customer_city": "rio de janeiro", "customer_state": "rj"},
            {"customer_id": "c1", "customer_unique_id": "u1", "customer_zip_code_prefix": "01037", "customer_city": "sao paulo", "customer_state": "sp"},
        ]
    ).to_csv(raw / "olist_customers_dataset.csv", index=False)

    pd.DataFrame(
        [
            {"geolocation_zip_code_prefix": "01037", "geolocation_lat": -23.54, "geolocation_lng": -46.63, "geolocation_city": "sao paulo", "geolocation_state": "SP"},
            {"geolocation_zip_code_prefix": "01037", "geolocation_lat": -23.55, "geolocation_lng": -46.64, "geolocation_city": "sao paulo", "geolocation_state": "SP"},
            {"geolocation_zip_code_prefix": "20040", "geolocation_lat": -22.90, "geolocation_lng": -43.17, "geolocation_city": "rio de janeiro", "geolocation_state": "RJ"},
            {"geolocation_zip_code_prefix": "99999", "geolocation_lat": 41.90, "geolocation_lng": 12.49, "geolocation_city": "rome", "geolocation_state": "XX"},
        ]
    ).to_csv(raw / "olist_geolocation_dataset.csv", index=False)

    pd.DataFrame(
        [
            {"seller_id": "s1", "seller_zip_code_prefix": "01037", "seller_city": "sao paulo", "seller_state": "SP"},
        ]
    ).to_csv(raw / "olist_sellers_dataset.csv", index=False)

    pd.DataFrame(
        [
            {
                "product_id": "p1",
                "product_category_name": "beleza_saude",
                "product_name_lenght": 20,
                "product_description_lenght": 100,
                "product_photos_qty": 2,
                "product_weight_g": 500,
                "product_length_cm": 10,
                "product_height_cm": 5,
                "product_width_cm": 8,
            },
            {
                "product_id": "p_bad",
                "product_category_name": "beleza_saude",
                "product_name_lenght": 10,
                "product_description_lenght": 10,
                "product_photos_qty": 1,
                "product_weight_g": -50,
                "product_length_cm": 10,
                "product_height_cm": 5,
                "product_width_cm": 8,
            },
        ]
    ).to_csv(raw / "olist_products_dataset.csv", index=False)

    (raw / "product_category_name_translation.csv").write_text(
        "\ufeffproduct_category_name,product_category_name_english\nbeleza_saude,health_beauty\n",
        encoding="utf-8",
    )

    # o1 delivered LATE (known on Jan 25)
    # o2 purchased Jan 15 BEFORE o1 is delivered -> MUST NOT see o1's delay!
    # o3 purchased Feb 01 AFTER o1 is delivered -> MUST see o1's delay (prior_count=1, prior_delay_rate=1.0)!
    # o_bad has impossible timeline (delivered before purchase) -> quarantined!
    pd.DataFrame(
        [
            {
                "order_id": "o1",
                "customer_id": "c1",
                "order_status": "delivered",
                "order_purchase_timestamp": "2018-01-01 10:00:00",
                "order_approved_at": "2018-01-01 11:00:00",
                "order_delivered_carrier_date": "2018-01-03 10:00:00",
                "order_delivered_customer_date": "2018-01-25 10:00:00",
                "order_estimated_delivery_date": "2018-01-20 00:00:00",
            },
            {
                "order_id": "o2",
                "customer_id": "c2",
                "order_status": "delivered",
                "order_purchase_timestamp": "2018-01-15 10:00:00",
                "order_approved_at": "2018-01-15 11:00:00",
                "order_delivered_carrier_date": "2018-01-16 10:00:00",
                "order_delivered_customer_date": "2018-01-22 10:00:00",
                "order_estimated_delivery_date": "2018-01-30 00:00:00",
            },
            {
                "order_id": "o3",
                "customer_id": "c1",
                "order_status": "delivered",
                "order_purchase_timestamp": "2018-02-01 10:00:00",
                "order_approved_at": "2018-02-01 11:00:00",
                "order_delivered_carrier_date": "2018-02-02 10:00:00",
                "order_delivered_customer_date": "2018-02-05 10:00:00",
                "order_estimated_delivery_date": "2018-02-15 00:00:00",
            },
            {
                "order_id": "o_bad",
                "customer_id": "c1",
                "order_status": "delivered",
                "order_purchase_timestamp": "2018-02-10 10:00:00",
                "order_approved_at": "2018-02-10 11:00:00",
                "order_delivered_carrier_date": "2018-02-09 10:00:00",
                "order_delivered_customer_date": "2018-02-08 10:00:00",
                "order_estimated_delivery_date": "2018-02-20 00:00:00",
            },
        ]
    ).to_csv(raw / "olist_orders_dataset.csv", index=False)

    pd.DataFrame(
        [
            {"order_id": "o1", "order_item_id": 1, "product_id": "p1", "seller_id": "s1", "shipping_limit_date": "2018-01-05 00:00:00", "price": 100.0, "freight_value": 15.0},
            {"order_id": "o2", "order_item_id": 1, "product_id": "p1", "seller_id": "s1", "shipping_limit_date": "2018-01-20 00:00:00", "price": 50.0, "freight_value": 10.0},
            {"order_id": "o3", "order_item_id": 1, "product_id": "p1", "seller_id": "s1", "shipping_limit_date": "2018-02-05 00:00:00", "price": 80.0, "freight_value": 12.0},
            {"order_id": "o3", "order_item_id": 2, "product_id": "p1", "seller_id": "s1", "shipping_limit_date": "2018-02-05 00:00:00", "price": -5.0, "freight_value": 1.0},
            {"order_id": "o_orphan", "order_item_id": 1, "product_id": "p1", "seller_id": "s1", "shipping_limit_date": "2018-02-05 00:00:00", "price": 10.0, "freight_value": 1.0},
        ]
    ).to_csv(raw / "olist_order_items_dataset.csv", index=False)

    pd.DataFrame(
        [
            {"order_id": "o1", "payment_sequential": 1, "payment_type": "credit_card", "payment_installments": 2, "payment_value": 115.0},
            {"order_id": "o2", "payment_sequential": 1, "payment_type": "boleto", "payment_installments": 1, "payment_value": 60.0},
            {"order_id": "o3", "payment_sequential": 1, "payment_type": "credit_card", "payment_installments": 1, "payment_value": 92.0},
        ]
    ).to_csv(raw / "olist_order_payments_dataset.csv", index=False)

    pd.DataFrame(
        [
            {"review_id": "r1", "order_id": "o1", "review_score": 2, "review_comment_title": "late", "review_comment_message": "slow", "review_creation_date": "2018-01-26 00:00:00", "review_answer_timestamp": "2018-01-27 00:00:00"},
            {"review_id": "r2", "order_id": "o2", "review_score": 5, "review_comment_title": "", "review_comment_message": "", "review_creation_date": "2018-01-23 00:00:00", "review_answer_timestamp": "2018-01-24 00:00:00"},
            {"review_id": "r_bad", "order_id": "o3", "review_score": 9, "review_comment_title": "", "review_comment_message": "", "review_creation_date": "2018-02-06 00:00:00", "review_answer_timestamp": "2018-02-07 00:00:00"},
        ]
    ).to_csv(raw / "olist_order_reviews_dataset.csv", index=False)

    return raw
