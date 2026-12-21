import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class InventorySimulationRequest(BaseModel):
    scenario_name: str = Field(default="Untitled Simulation", min_length=1, max_length=150)
    category_name_en: str | None = Field(default=None, max_length=120)
    current_stock: float = Field(ge=0)
    avg_daily_demand: float | None = Field(default=None, ge=0)
    use_forecast_demand: bool = Field(
        default=False,
        description="If true and category_name_en provided, derive demand from 30d XGBoost forecast",
    )
    lead_time_days: int = Field(ge=1, le=365)
    safety_stock_days: int = Field(default=7, ge=0, le=180)
    planning_period_days: int = Field(default=30, ge=1, le=365)
    save: bool = False


class InventorySimulationResponse(BaseModel):
    id: uuid.UUID | None = None
    scenario_name: str
    category_name_en: str | None
    is_simulated: Literal[True] = True
    disclaimer: str = (
        "SIMULATED INVENTORY: The Olist dataset contains no real warehouse stock snapshots. "
        "Values are calculated from user inputs and/or forecasted demand."
    )
    demand_source: str
    current_stock: float
    avg_daily_demand: float
    forecasted_demand_period: float
    lead_time_days: int
    safety_stock_days: int
    planning_period_days: int
    lead_time_demand: float
    safety_stock_qty: float
    reorder_point: float
    target_inventory: float
    suggested_replenishment_qty: float
    projected_remaining_inventory: float
    estimated_stockout_risk: float
    risk_band: Literal["Low", "Medium", "High"]
    created_at: datetime | None = None
