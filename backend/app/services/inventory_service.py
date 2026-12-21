"""Inventory optimization simulator (explicitly labeled as simulated, not real stock)."""

from __future__ import annotations

import math
from typing import Any

from app.services.ml_service import get_demand_forecaster


def simulate_inventory(
    *,
    scenario_name: str,
    current_stock: float,
    lead_time_days: int,
    safety_stock_days: int,
    planning_period_days: int,
    category_name_en: str | None = None,
    avg_daily_demand: float | None = None,
    use_forecast_demand: bool = False,
) -> dict[str, Any]:
    demand_source = "user_input"
    if use_forecast_demand:
        if not category_name_en:
            raise ValueError("category_name_en is required when use_forecast_demand=True")
        forecaster = get_demand_forecaster()
        fc = forecaster.forecast(category_name_en.lower().strip(), horizon="30d")
        # 4 weekly predictions approximate 28 days of demand
        daily_from_fc = float(fc["predicted"].sum()) / 28.0
        avg_daily_demand = round(daily_from_fc, 4)
        demand_source = "xgboost_30d_forecast"
    elif avg_daily_demand is None:
        raise ValueError("avg_daily_demand must be provided when use_forecast_demand=False")

    lead_time_demand = round(avg_daily_demand * lead_time_days, 2)
    safety_stock_qty = round(avg_daily_demand * safety_stock_days, 2)
    reorder_point = round(lead_time_demand + safety_stock_qty, 2)
    forecasted_period_demand = round(avg_daily_demand * planning_period_days, 2)
    target_inventory = round(forecasted_period_demand + safety_stock_qty, 2)
    suggested_replenishment_qty = round(max(0.0, target_inventory - current_stock), 2)
    projected_remaining = round(current_stock - forecasted_period_demand, 2)

    # Smooth stockout risk proxy comparing current stock against reorder point & lead-time demand
    if avg_daily_demand == 0:
        risk = 0.0
    elif current_stock >= reorder_point * 1.25:
        risk = 0.05
    elif current_stock <= 0:
        risk = 1.0
    else:
        ratio = (reorder_point - current_stock) / max(lead_time_demand, 1.0)
        risk = 1.0 / (1.0 + math.exp(-3.0 * ratio))
        risk = round(min(0.99, max(0.01, risk)), 4)

    if risk >= 0.65:
        risk_band = "High"
    elif risk >= 0.30:
        risk_band = "Medium"
    else:
        risk_band = "Low"

    return {
        "scenario_name": scenario_name,
        "category_name_en": category_name_en.lower().strip() if category_name_en else None,
        "is_simulated": True,
        "demand_source": demand_source,
        "current_stock": round(current_stock, 2),
        "avg_daily_demand": round(avg_daily_demand, 4),
        "forecasted_demand_period": forecasted_period_demand,
        "lead_time_days": lead_time_days,
        "safety_stock_days": safety_stock_days,
        "planning_period_days": planning_period_days,
        "lead_time_demand": lead_time_demand,
        "safety_stock_qty": safety_stock_qty,
        "reorder_point": reorder_point,
        "target_inventory": target_inventory,
        "suggested_replenishment_qty": suggested_replenishment_qty,
        "projected_remaining_inventory": projected_remaining,
        "estimated_stockout_risk": risk,
        "risk_band": risk_band,
    }
