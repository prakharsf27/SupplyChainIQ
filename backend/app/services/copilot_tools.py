"""Read-only, allowlisted analytics tool layer for the SupplyChainIQ AI Copilot.

Strictly prohibits arbitrary SQL, write operations, or unrestricted table access.
Every returned payload explicitly tags its data origin:
- historical_olist_2016_2018
- ml_prediction_xgboost_v1
- simulated_inventory
- pipeline_metadata
"""

from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import InventoryScenario, ModelRegistry, PipelineExecution, PredictionLog
from app.services.analytics_service import (
    get_category_performance,
    get_dashboard_summary,
    get_delivery_status_stats,
    get_delivery_time_buckets,
    get_demand_trends,
    get_state_delivery_stats,
    list_sellers,
)
from app.services.ml_service import get_demand_forecaster

logger = logging.getLogger("supplychainiq.copilot.tools")


def get_allowlisted_tools() -> list[str]:
    return [
        "get_dashboard_kpis",
        "get_delivery_delay_analysis",
        "get_demand_forecast_summary",
        "get_seller_performance_summary",
        "get_recent_delivery_predictions",
        "get_inventory_simulation_summary",
        "get_pipeline_health_summary",
    ]


def _tool_dashboard_kpis(db: Session) -> dict[str, Any]:
    summary = get_dashboard_summary(db)
    top_cats = get_category_performance(db, limit=8)
    recent_months = get_demand_trends(db, granularity="month")[-6:]
    return {
        "data_origin": "historical_olist_2016_2018",
        "note": "Historical e-commerce dataset spanning 2016-2018, NOT current live business data.",
        "summary": summary,
        "top_categories_by_revenue": top_cats,
        "recent_monthly_trend": recent_months,
    }


def _tool_delivery_delay_analysis(db: Session) -> dict[str, Any]:
    states = get_state_delivery_stats(db)
    worst_states = sorted(
        [s for s in states if s["delivered_orders"] >= 100],
        key=lambda s: s["delay_rate_pct"],
        reverse=True,
    )[:6]
    best_states = sorted(
        [s for s in states if s["delivered_orders"] >= 100],
        key=lambda s: s["delay_rate_pct"],
    )[:5]
    return {
        "data_origin": "historical_olist_2016_2018",
        "status_distribution": get_delivery_status_stats(db),
        "delivery_time_buckets": get_delivery_time_buckets(db),
        "highest_delay_states_min100_orders": worst_states,
        "lowest_delay_states_min100_orders": best_states,
    }


def _tool_demand_forecast_summary(_: Session) -> dict[str, Any]:
    forecaster = get_demand_forecaster()
    df = forecaster.forecasts
    horizons: dict[str, Any] = {}
    for label, weeks in (("7d", 1), ("30d", 4), ("90d", 13)):
        sub = df.loc[df["horizon_step"] <= weeks]
        top_cats = (
            sub.groupby("category_name_en", as_index=False)
            .agg(
                predicted_qty=("predicted", "sum"),
                lower_80=("lower_80", "sum"),
                upper_80=("upper_80", "sum"),
            )
            .sort_values("predicted_qty", ascending=False)
            .head(8)
        )
        horizons[label] = {
            "weeks_represented": weeks,
            "total_predicted_units": round(float(sub["predicted"].sum()), 1),
            "top_categories": [
                {
                    "category": str(r["category_name_en"]),
                    "predicted_qty": round(float(r["predicted_qty"]), 1),
                    "lower_80": round(float(r["lower_80"]), 1),
                    "upper_80": round(float(r["upper_80"]), 1),
                }
                for r in top_cats.to_dict(orient="records")
            ],
        }
    return {
        "data_origin": "ml_prediction_xgboost_v1",
        "granularity": "weekly_category",
        "last_complete_history_week": forecaster.metadata.get("panel_meta", {}).get(
            "last_complete_week"
        ),
        "horizons": horizons,
    }


def _tool_seller_performance_summary(db: Session) -> dict[str, Any]:
    worst = list_sellers(
        db, page=1, page_size=5, min_orders=20, sort_by="reliability_score", sort_dir="asc"
    )["items"]
    best = list_sellers(
        db, page=1, page_size=5, min_orders=20, sort_by="reliability_score", sort_dir="desc"
    )["items"]
    return {
        "data_origin": "historical_olist_2016_2018",
        "entity_type": "marketplace_seller",
        "note": "Olist sellers are marketplace sellers, not manufacturers or verified suppliers. Min 20 orders.",
        "lowest_reliability_sellers": worst,
        "highest_reliability_sellers": best,
    }


def _tool_recent_delivery_predictions(db: Session) -> dict[str, Any]:
    logs = (
        db.execute(select(PredictionLog).order_by(PredictionLog.created_at.desc()).limit(10))
        .scalars()
        .all()
    )
    model = db.execute(
        select(ModelRegistry).where(
            ModelRegistry.model_name == "supplychainiq_delivery_delay_classifier",
            ModelRegistry.is_active.is_(True),
        )
    ).scalar_one_or_none()
    return {
        "data_origin": "ml_prediction_xgboost_v1",
        "active_model": {
            "name": model.model_name if model else "supplychainiq_delivery_delay_classifier",
            "version": model.version if model else "1",
            "algorithm": model.algorithm if model else "xgboost",
            "note": (
                "Class-weighted scores (scale_pos_weight=10.065); "
                "risk bands Low<0.50, Medium 0.50-0.69, High>=0.70."
            ),
        },
        "recent_scored_count": len(logs),
        "recent_predictions": [
            {
                "order_id": log.order_id,
                "delay_probability": float(log.delay_probability),
                "risk_level": log.risk_level,
                "top_factors": (log.shap_top_factors or [])[:3],
            }
            for log in logs
        ],
    }


def _tool_inventory_simulation_summary(db: Session) -> dict[str, Any]:
    rows = (
        db.execute(
            select(InventoryScenario).order_by(InventoryScenario.created_at.desc()).limit(8)
        )
        .scalars()
        .all()
    )
    return {
        "data_origin": "simulated_inventory",
        "disclaimer": (
            "SIMULATED VALUES ONLY: Olist has no real warehouse stock snapshots. "
            "Scenarios reflect user-entered parameters and/or forecasted demand."
        ),
        "saved_scenarios_count": len(rows),
        "scenarios": [
            {
                "scenario_name": r.scenario_name,
                "category_name_en": r.category_name_en,
                "current_stock": float(r.current_stock),
                "avg_daily_demand": float(r.avg_daily_demand),
                "lead_time_days": r.lead_time_days,
                "reorder_point": float(r.reorder_point),
                "suggested_replenishment_qty": float(r.suggested_replenishment_qty),
                "estimated_stockout_risk": float(r.estimated_stockout_risk),
                "risk_band": r.risk_band,
            }
            for r in rows
        ],
    }


def _tool_pipeline_health_summary(db: Session) -> dict[str, Any]:
    latest = db.execute(
        select(PipelineExecution).order_by(PipelineExecution.started_at.desc()).limit(1)
    ).scalar_one_or_none()
    if latest is None:
        return {
            "data_origin": "pipeline_metadata",
            "status": "no_executions_recorded",
        }
    return {
        "data_origin": "pipeline_metadata",
        "latest_run": {
            "pipeline_name": latest.pipeline_name,
            "layer": latest.layer,
            "status": latest.status,
            "records_processed": latest.records_processed,
            "records_rejected": latest.records_rejected,
            "quality_summary": latest.quality_summary,
            "started_at": latest.started_at.isoformat() if latest.started_at else None,
            "finished_at": latest.finished_at.isoformat() if latest.finished_at else None,
        },
    }


def _select_tools_for_prompt(prompt: str) -> list[str]:
    q = prompt.lower()
    selected: list[str] = []

    def add(name: str) -> None:
        if name not in selected:
            selected.append(name)

    if any(
        k in q
        for k in (
            "kpi",
            "summary",
            "summarize",
            "overview",
            "revenue",
            "order",
            "overall",
            "performance",
            "risk",
            "report",
            "executive",
        )
    ):
        add("get_dashboard_kpis")
    if any(
        k in q
        for k in (
            "delay",
            "late",
            "state",
            "region",
            "shipment",
            "delivery",
            "transit",
            "slow",
            "sla",
            "risk",
            "improve",
        )
    ):
        add("get_delivery_delay_analysis")
    if any(
        k in q
        for k in (
            "demand",
            "forecast",
            "category",
            "categories",
            "trend",
            "predict",
            "future",
            "week",
            "month",
            "quarter",
            "inventory",
            "stock",
        )
    ):
        add("get_demand_forecast_summary")
    if any(
        k in q
        for k in ("seller", "vendor", "merchant", "poor", "worst", "best", "rank", "reliability", "risk")
    ):
        add("get_seller_performance_summary")
    if any(k in q for k in ("score", "prediction", "shap", "probability", "risk", "delay")):
        add("get_recent_delivery_predictions")
    if any(
        k in q
        for k in (
            "inventory",
            "stock",
            "reorder",
            "replenish",
            "safety",
            "buffer",
            "simulation",
            "scenario",
            "risk",
        )
    ):
        add("get_inventory_simulation_summary")
    if any(k in q for k in ("pipeline", "etl", "quality", "data freshness", "bronze", "silver", "gold", "ingestion")):
        add("get_pipeline_health_summary")

    if not selected:
        add("get_dashboard_kpis")
        add("get_delivery_delay_analysis")
    return selected


def gather_grounded_context(
    db: Session,
    prompt: str,
    max_chars: int = 12000,
) -> dict[str, Any]:
    """Execute selected read-only tools and bound total serialized context size."""
    registry = {
        "get_dashboard_kpis": _tool_dashboard_kpis,
        "get_delivery_delay_analysis": _tool_delivery_delay_analysis,
        "get_demand_forecast_summary": _tool_demand_forecast_summary,
        "get_seller_performance_summary": _tool_seller_performance_summary,
        "get_recent_delivery_predictions": _tool_recent_delivery_predictions,
        "get_inventory_simulation_summary": _tool_inventory_simulation_summary,
        "get_pipeline_health_summary": _tool_pipeline_health_summary,
    }
    tool_names = _select_tools_for_prompt(prompt)
    context: dict[str, Any] = {}
    used_chars = 0

    for name in tool_names:
        try:
            payload = registry[name](db)
        except Exception as exc:
            logger.warning("Copilot tool %s failed: %s", name, exc.__class__.__name__)
            payload = {"error": f"Tool '{name}' data is currently unavailable."}
        serialized = json.dumps(payload, default=str)
        if used_chars + len(serialized) <= max_chars or not context:
            context[name] = payload
            used_chars += len(serialized)
        else:
            context[name] = {"truncated": True, "reason": "context_budget_reached"}
    return context
