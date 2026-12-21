"""Seed canonical roles and Phase 3 ML metadata/metrics into PostgreSQL idempotently."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.dialects.postgresql import insert as pg_insert  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.security import CANONICAL_ROLES  # noqa: E402
from app.db.session import get_engine  # noqa: E402
from app.models import ModelMetric, ModelRegistry, Role  # noqa: E402


def seed_canonical_roles() -> None:
    engine = get_engine()
    with engine.begin() as conn:
        for name, desc in CANONICAL_ROLES:
            conn.execute(
                pg_insert(Role.__table__)
                .values(name=name, description=desc)
                .on_conflict_do_nothing(index_elements=["name"])
            )
    print("Seeded canonical roles: admin, analyst, viewer")


def _upsert_model_registry(
    session: Session,
    *,
    model_name: str,
    task_type: str,
    algorithm: str,
    version: str,
    trained_at: datetime,
    metadata_json: dict,
) -> ModelRegistry:
    existing = session.execute(
        select(ModelRegistry).where(
            ModelRegistry.model_name == model_name,
            ModelRegistry.version == version,
        )
    ).scalar_one_or_none()
    if existing is not None:
        existing.metadata_json = metadata_json
        existing.is_active = True
        session.flush()
        return existing

    obj = ModelRegistry(
        model_name=model_name,
        task_type=task_type,
        algorithm=algorithm,
        version=version,
        is_active=True,
        trained_at=trained_at,
        metadata_json=metadata_json,
    )
    session.add(obj)
    session.flush()
    return obj


def _replace_model_metrics(session: Session, model_id, metrics_rows: list[tuple[str, str, float, dict | None]]) -> None:
    existing = session.execute(select(ModelMetric).where(ModelMetric.model_id == model_id)).scalars().all()
    for row in existing:
        session.delete(row)
    session.flush()
    for split_name, metric_name, val, meta in metrics_rows:
        session.add(
            ModelMetric(
                model_id=model_id,
                split_name=split_name,
                metric_name=metric_name,
                metric_value=Decimal(str(round(float(val), 6))),
                metadata_json=meta,
            )
        )


def sync_phase3_models() -> None:
    artifacts_root = PROJECT_ROOT / "ml" / "artifacts"
    engine = get_engine()

    with Session(engine) as session:
        # 1. Delivery Delay Champion
        deliv_meta_path = artifacts_root / "delivery" / "metadata.json"
        deliv_metrics_path = artifacts_root / "delivery" / "metrics.json"
        if deliv_meta_path.is_file() and deliv_metrics_path.is_file():
            dm = json.loads(deliv_meta_path.read_text(encoding="utf-8"))
            dmet = json.loads(deliv_metrics_path.read_text(encoding="utf-8"))
            reg = _upsert_model_registry(
                session,
                model_name="supplychainiq_delivery_delay_classifier",
                task_type=dm["task_type"],
                algorithm=dm["model_name"],
                version="1",
                trained_at=datetime.fromisoformat(dm["trained_at"]),
                metadata_json={
                    "selected_threshold": dm["selected_threshold"],
                    "risk_thresholds": dm["risk_thresholds"],
                    "splits": dm["splits"],
                    "params": dm["params"],
                },
            )
            rows: list[tuple[str, str, float, dict | None]] = []
            for m in dmet["models"]:
                algo = m["model_name"]
                for split_key, split_label in (
                    ("val_metrics_050", f"val_050:{algo}"),
                    ("test_metrics_050", f"test_050:{algo}"),
                    ("test_metrics_tuned", f"test_tuned:{algo}"),
                ):
                    blk = m[split_key]
                    for mn in ("accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc", "threshold"):
                        if mn in blk:
                            rows.append((split_label, mn, float(blk[mn]), blk.get("confusion_matrix") if mn == "f1" else None))
            _replace_model_metrics(session, reg.id, rows)
            print("Synced delivery model registry & metrics (xgboost v1)")

        # 2. Demand Forecasting Champion
        dem_meta_path = artifacts_root / "demand" / "metadata.json"
        dem_metrics_path = artifacts_root / "demand" / "metrics.json"
        if dem_meta_path.is_file() and dem_metrics_path.is_file():
            fm = json.loads(dem_meta_path.read_text(encoding="utf-8"))
            fmet = json.loads(dem_metrics_path.read_text(encoding="utf-8"))
            reg = _upsert_model_registry(
                session,
                model_name="supplychainiq_demand_forecaster",
                task_type=fm["task_type"],
                algorithm=fm["champion_model"],
                version="1",
                trained_at=datetime.fromisoformat(fm["trained_at"]),
                metadata_json={
                    "panel_meta": fm["panel_meta"],
                    "backtest_strategy": fm["backtest_strategy"],
                    "horizon_mapping": fm["horizon_mapping"],
                    "interval_method": fm["interval_method"],
                },
            )
            rows = []
            for m in fmet["models"]:
                algo = m["model_name"]
                for split_key, split_label in (
                    ("overall", f"backtest_overall:{algo}"),
                    ("top20_categories", f"backtest_top20:{algo}"),
                ):
                    blk = m[split_key]
                    for mn in ("mae", "rmse", "wape", "bias"):
                        if blk.get(mn) is not None:
                            rows.append((split_label, mn, float(blk[mn]), None))
            _replace_model_metrics(session, reg.id, rows)
            print("Synced demand model registry & metrics (xgboost v1)")

        session.commit()


if __name__ == "__main__":
    seed_canonical_roles()
    sync_phase3_models()
