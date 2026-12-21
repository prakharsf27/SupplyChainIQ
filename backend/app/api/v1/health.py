import time
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Response, status

from app.core.config import Settings, get_settings
from app.db.session import check_database_health
from app.schemas.health import (
    DatabaseHealth,
    HealthResponse,
    LivenessResponse,
    ReadinessResponse,
    ServiceStatus,
)

router = APIRouter(prefix="/health", tags=["Health"])

_STARTED_AT = time.monotonic()


@router.get("", response_model=HealthResponse, summary="Full service health check")
def get_health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    db_status, latency_ms, error = check_database_health()
    overall = "healthy" if db_status == "connected" else "degraded"
    return HealthResponse(
        status=overall,
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        timestamp=datetime.now(UTC),
        uptime_seconds=round(time.monotonic() - _STARTED_AT, 2),
        database=DatabaseHealth(status=db_status, latency_ms=latency_ms, error=error),  # type: ignore[arg-type]
        capabilities=ServiceStatus(bedrock_configured=settings.is_bedrock_configured),
    )


@router.get("/live", response_model=LivenessResponse, summary="Liveness probe")
def get_liveness() -> LivenessResponse:
    return LivenessResponse(status="alive", timestamp=datetime.now(UTC))


@router.get("/ready", response_model=ReadinessResponse, summary="Readiness probe")
def get_readiness(response: Response) -> ReadinessResponse:
    db_status, latency_ms, error = check_database_health()
    db_health = DatabaseHealth(status=db_status, latency_ms=latency_ms, error=error)  # type: ignore[arg-type]
    if db_status != "connected":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadinessResponse(
            status="not_ready",
            database=db_health,
            timestamp=datetime.now(UTC),
        )
    return ReadinessResponse(
        status="ready",
        database=db_health,
        timestamp=datetime.now(UTC),
    )
