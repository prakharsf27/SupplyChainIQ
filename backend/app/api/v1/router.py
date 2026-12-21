from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.copilot import router as copilot_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.forecasts import router as forecasts_router
from app.api.v1.health import router as health_router
from app.api.v1.inventory import router as inventory_router
from app.api.v1.models import router as models_router
from app.api.v1.pipeline import router as pipeline_router
from app.api.v1.predictions import router as predictions_router
from app.api.v1.reports import router as reports_router
from app.api.v1.sellers import router as sellers_router
from app.api.v1.shipments import router as shipments_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(dashboard_router)
api_router.include_router(shipments_router)
api_router.include_router(sellers_router)
api_router.include_router(forecasts_router)
api_router.include_router(predictions_router)
api_router.include_router(inventory_router)
api_router.include_router(reports_router)
api_router.include_router(pipeline_router)
api_router.include_router(models_router)
api_router.include_router(copilot_router)
