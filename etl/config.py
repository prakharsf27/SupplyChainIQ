from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATA_BRONZE_DIR = PROJECT_ROOT / "data" / "bronze"
DATA_SILVER_DIR = PROJECT_ROOT / "data" / "silver"
DATA_GOLD_DIR = PROJECT_ROOT / "data" / "gold"
BRONZE_MANIFEST_PATH = DATA_BRONZE_DIR / "bronze_manifest.json"
DQ_REPORT_JSON_PATH = DATA_GOLD_DIR / "data_quality_report.json"


@dataclass(frozen=True)
class SourceDatasetSpec:
    logical_name: str
    filename: str
    encoding: str = "utf-8"


REQUIRED_SOURCE_DATASETS: tuple[SourceDatasetSpec, ...] = (
    SourceDatasetSpec("customers", "olist_customers_dataset.csv"),
    SourceDatasetSpec("geolocation", "olist_geolocation_dataset.csv"),
    SourceDatasetSpec("order_items", "olist_order_items_dataset.csv"),
    SourceDatasetSpec("order_payments", "olist_order_payments_dataset.csv"),
    SourceDatasetSpec("order_reviews", "olist_order_reviews_dataset.csv"),
    SourceDatasetSpec("orders", "olist_orders_dataset.csv"),
    SourceDatasetSpec("products", "olist_products_dataset.csv"),
    SourceDatasetSpec("sellers", "olist_sellers_dataset.csv"),
    SourceDatasetSpec(
        "category_translation",
        "product_category_name_translation.csv",
        encoding="utf-8-sig",
    ),
)

# Permissive Brazil geographic bounding box to quarantine obvious coordinate errors.
BRAZIL_LAT_MIN = -35.0
BRAZIL_LAT_MAX = 6.0
BRAZIL_LNG_MIN = -75.0
BRAZIL_LNG_MAX = -28.0
