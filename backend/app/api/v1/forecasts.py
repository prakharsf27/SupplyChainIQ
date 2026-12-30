from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import AuthenticatedUser, require_roles
from app.db.session import get_db
from app.models import DemandForecast, ForecastRun, ModelRegistry
from app.schemas.ml import (
    BacktestEvaluationResponse,
    BacktestOptionsResponse,
    ForecastGenerateRequest,
    ForecastRow,
    ForecastRunResponse,
    ForecastRunSummary,
)
from app.services.backtest_service import get_demand_backtest_service
from app.services.ml_service import get_demand_forecaster

router = APIRouter(prefix="/forecasts", tags=["Demand Forecasting"])

HORIZON_MAP = {"7d": 1, "30d": 4, "90d": 13}


@router.get(
    "/categories",
    response_model=list[str],
    dependencies=[Depends(require_roles("admin", "analyst", "viewer"))],
)
def list_forecast_categories() -> list[str]:
    return get_demand_forecaster().get_categories()


@router.get(
    "/history",
    response_model=list[ForecastRunSummary],
    dependencies=[Depends(require_roles("admin", "analyst", "viewer"))],
)
def list_forecast_runs(
    limit: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[ForecastRunSummary]:
    runs = (
        db.execute(select(ForecastRun).order_by(ForecastRun.created_at.desc()).limit(limit))
        .scalars()
        .all()
    )
    return [
        ForecastRunSummary(
            id=r.id,
            horizon_label=r.horizon_label,
            horizon_weeks=r.horizon_weeks,
            category_filter=r.category_filter,
            total_predicted_units=float(r.total_predicted_units),
            created_at=r.created_at,
        )
        for r in runs
    ]


@router.get(
    "/history/{run_id}",
    response_model=list[ForecastRow],
    dependencies=[Depends(require_roles("admin", "analyst", "viewer"))],
)
def get_forecast_run_rows(run_id: uuid.UUID, db: Session = Depends(get_db)) -> list[ForecastRow]:
    rows = (
        db.execute(
            select(DemandForecast)
            .where(DemandForecast.run_id == run_id)
            .order_by(DemandForecast.category_name_en, DemandForecast.horizon_step)
        )
        .scalars()
        .all()
    )
    if not rows:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Forecast run not found")
    return [
        ForecastRow(
            category_name_en=r.category_name_en,
            week_start_date=r.week_start_date,
            horizon_step=r.horizon_step,
            predicted_qty=float(r.predicted_qty),
            lower_80=float(r.lower_80),
            upper_80=float(r.upper_80),
            lower_95=float(r.lower_95),
            upper_95=float(r.upper_95),
        )
        for r in rows
    ]


@router.post("/generate", response_model=ForecastRunResponse)
def generate_forecasts(
    payload: ForecastGenerateRequest,
    user: AuthenticatedUser = Depends(require_roles("admin", "analyst")),
    db: Session = Depends(get_db),
) -> ForecastRunResponse:
    forecaster = get_demand_forecaster()
    max_step = HORIZON_MAP[payload.horizon]
    available = set(forecaster.get_categories())

    df = forecaster.forecasts.loc[forecaster.forecasts["horizon_step"] <= max_step].copy()
    if payload.categories:
        requested = [c.lower().strip() for c in payload.categories if c.strip()]
        invalid = [c for c in requested if c not in available]
        if invalid:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Unknown category name(s): {invalid}",
            )
        df = df.loc[df["category_name_en"].isin(requested)]

    df = df.sort_values(["category_name_en", "horizon_step"])
    total_pred = round(float(df["predicted"].sum()), 2)
    total_l80 = round(float(df["lower_80"].sum()), 2)
    total_u80 = round(float(df["upper_80"].sum()), 2)

    cat_totals = (
        df.groupby("category_name_en", as_index=False)
        .agg(
            predicted_qty=("predicted", "sum"),
            lower_80=("lower_80", "sum"),
            upper_80=("upper_80", "sum"),
        )
        .sort_values("predicted_qty", ascending=False)
    )
    cat_totals_list = [
        {
            "category_name_en": r["category_name_en"],
            "predicted_qty": round(float(r["predicted_qty"]), 2),
            "lower_80": round(float(r["lower_80"]), 2),
            "upper_80": round(float(r["upper_80"]), 2),
        }
        for r in cat_totals.to_dict(orient="records")
    ]

    model_row = db.execute(
        select(ModelRegistry).where(
            ModelRegistry.model_name == "supplychainiq_demand_forecaster",
            ModelRegistry.is_active.is_(True),
        )
    ).scalar_one_or_none()

    run_id: uuid.UUID | None = None
    if payload.persist:
        run_obj = ForecastRun(
            requested_by=user.id,
            model_id=model_row.id if model_row else None,
            horizon_label=payload.horizon,
            horizon_weeks=max_step,
            category_filter=",".join(payload.categories) if payload.categories else None,
            total_predicted_units=Decimal(str(total_pred)),
        )
        db.add(run_obj)
        db.flush()
        run_id = run_obj.id

        db.add_all(
            [
                DemandForecast(
                    run_id=run_obj.id,
                    category_name_en=str(r["category_name_en"]),
                    week_start_date=r["week_start_date"],
                    horizon_step=int(r["horizon_step"]),
                    predicted_qty=Decimal(str(round(float(r["predicted"]), 2))),
                    lower_80=Decimal(str(round(float(r["lower_80"]), 2))),
                    upper_80=Decimal(str(round(float(r["upper_80"]), 2))),
                    lower_95=Decimal(str(round(float(r["lower_95"]), 2))),
                    upper_95=Decimal(str(round(float(r["upper_95"]), 2))),
                )
                for r in df.to_dict(orient="records")
            ]
        )
        db.commit()

    weekly_series = [
        ForecastRow(
            category_name_en=str(r["category_name_en"]),
            week_start_date=r["week_start_date"],
            horizon_step=int(r["horizon_step"]),
            predicted_qty=round(float(r["predicted"]), 2),
            lower_80=round(float(r["lower_80"]), 2),
            upper_80=round(float(r["upper_80"]), 2),
            lower_95=round(float(r["lower_95"]), 2),
            upper_95=round(float(r["upper_95"]), 2),
        )
        for r in df.to_dict(orient="records")
    ]
    return ForecastRunResponse(
        run_id=run_id,
        model_name="supplychainiq_demand_forecaster",
        model_version=model_row.version if model_row else "1",
        horizon_label=payload.horizon,
        horizon_weeks=max_step,
        total_predicted_units=total_pred,
        total_lower_80=total_l80,
        total_upper_80=total_u80,
        category_totals=cat_totals_list,
        weekly_series=weekly_series,
    )


@router.get(
    "/backtest/options",
    response_model=BacktestOptionsResponse,
    dependencies=[Depends(require_roles("admin", "analyst", "viewer"))],
)
def get_backtest_options() -> BacktestOptionsResponse:
    try:
        return BacktestOptionsResponse(**get_demand_backtest_service().get_options())
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc


@router.get(
    "/backtest",
    response_model=BacktestEvaluationResponse,
    dependencies=[Depends(require_roles("admin", "analyst", "viewer"))],
)
def get_backtest_evaluation(
    cutoff_date: str = Query(..., description="Complete historical cutoff week (YYYY-MM-DD)"),
    horizon: str = Query(default="30d", description="Forecast horizon: 7d, 30d, or 90d"),
    category: str | None = Query(default=None, description="Optional product category filter"),
    eval_weeks: int | None = Query(
        default=None, ge=1, le=13, description="Optional evaluation window inside horizon"
    ),
) -> BacktestEvaluationResponse:
    try:
        data = get_demand_backtest_service().evaluate(
            cutoff_date=cutoff_date,
            horizon=horizon,
            category=category,
            eval_weeks=eval_weeks,
        )
        return BacktestEvaluationResponse(**data)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
