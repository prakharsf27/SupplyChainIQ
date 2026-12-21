from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import AuthenticatedUser, require_roles
from app.db.session import get_db
from app.models import InventoryScenario
from app.schemas.inventory import InventorySimulationRequest, InventorySimulationResponse
from app.services.inventory_service import simulate_inventory

router = APIRouter(prefix="/inventory", tags=["Inventory Optimization Simulator"])


@router.post("/simulate", response_model=InventorySimulationResponse)
def run_inventory_simulation(
    payload: InventorySimulationRequest,
    user: AuthenticatedUser = Depends(require_roles("admin", "analyst")),
    db: Session = Depends(get_db),
) -> InventorySimulationResponse:
    try:
        res = simulate_inventory(
            scenario_name=payload.scenario_name,
            category_name_en=payload.category_name_en,
            current_stock=payload.current_stock,
            avg_daily_demand=payload.avg_daily_demand,
            use_forecast_demand=payload.use_forecast_demand,
            lead_time_days=payload.lead_time_days,
            safety_stock_days=payload.safety_stock_days,
            planning_period_days=payload.planning_period_days,
        )
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    if payload.save:
        obj = InventoryScenario(
            created_by=user.id,
            scenario_name=res["scenario_name"],
            category_name_en=res["category_name_en"],
            is_simulated=True,
            current_stock=Decimal(str(res["current_stock"])),
            avg_daily_demand=Decimal(str(res["avg_daily_demand"])),
            forecasted_demand_period=Decimal(str(res["forecasted_demand_period"])),
            lead_time_days=res["lead_time_days"],
            safety_stock_days=res["safety_stock_days"],
            planning_period_days=res["planning_period_days"],
            lead_time_demand=Decimal(str(res["lead_time_demand"])),
            safety_stock_qty=Decimal(str(res["safety_stock_qty"])),
            reorder_point=Decimal(str(res["reorder_point"])),
            target_inventory=Decimal(str(res["target_inventory"])),
            suggested_replenishment_qty=Decimal(str(res["suggested_replenishment_qty"])),
            projected_remaining_inventory=Decimal(str(res["projected_remaining_inventory"])),
            estimated_stockout_risk=Decimal(str(res["estimated_stockout_risk"])),
            risk_band=res["risk_band"],
        )
        db.add(obj)
        db.commit()
        db.refresh(obj)
        res["id"] = obj.id
        res["created_at"] = obj.created_at

    return InventorySimulationResponse(**res)


@router.get(
    "/scenarios",
    response_model=list[InventorySimulationResponse],
    dependencies=[Depends(require_roles("admin", "analyst", "viewer"))],
)
def list_inventory_scenarios(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[InventorySimulationResponse]:
    rows = (
        db.execute(
            select(InventoryScenario).order_by(InventoryScenario.created_at.desc()).limit(limit)
        )
        .scalars()
        .all()
    )
    return [
        InventorySimulationResponse(
            id=o.id,
            scenario_name=o.scenario_name,
            category_name_en=o.category_name_en,
            is_simulated=True,
            demand_source="saved_scenario",
            current_stock=float(o.current_stock),
            avg_daily_demand=float(o.avg_daily_demand),
            forecasted_demand_period=float(o.forecasted_demand_period or 0.0),
            lead_time_days=o.lead_time_days,
            safety_stock_days=o.safety_stock_days,
            planning_period_days=o.planning_period_days,
            lead_time_demand=float(o.lead_time_demand),
            safety_stock_qty=float(o.safety_stock_qty),
            reorder_point=float(o.reorder_point),
            target_inventory=float(o.target_inventory),
            suggested_replenishment_qty=float(o.suggested_replenishment_qty),
            projected_remaining_inventory=float(o.projected_remaining_inventory),
            estimated_stockout_risk=float(o.estimated_stockout_risk),
            risk_band=o.risk_band,  # type: ignore[arg-type]
            created_at=o.created_at,
        )
        for o in rows
    ]


@router.delete(
    "/scenarios/{scenario_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_inventory_scenario(
    scenario_id: uuid.UUID,
    user: AuthenticatedUser = Depends(require_roles("admin", "analyst")),
    db: Session = Depends(get_db),
) -> Response:
    obj = db.execute(
        select(InventoryScenario).where(InventoryScenario.id == scenario_id)
    ).scalar_one_or_none()
    if obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario not found")
    if user.role != "admin" and obj.created_by != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Cannot delete another user's scenario"
        )
    db.delete(obj)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
