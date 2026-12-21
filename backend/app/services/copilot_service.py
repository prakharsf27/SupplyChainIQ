"""GenAI Copilot foundation: provider abstraction + allowlisted analytics tool registry.

Never fabricates AI answers and never allows unrestricted SQL execution.
Actual Amazon Bedrock integration is scheduled for Phase 6.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.services.analytics_service import (
    get_dashboard_summary,
    get_state_delivery_stats,
    list_sellers,
)
from app.services.ml_service import get_demand_forecaster


class CopilotProviderUnavailableError(RuntimeError):
    """Raised when no live LLM provider (e.g., Amazon Bedrock) is configured."""


class LLMProvider(ABC):
    name: str

    @abstractmethod
    def generate(
        self,
        prompt: str,
        context_data: dict[str, Any],
        history: list[dict[str, str]],
    ) -> str: ...


class UnavailableProvider(LLMProvider):
    name = "unavailable"

    def generate(
        self,
        prompt: str,
        context_data: dict[str, Any],
        history: list[dict[str, str]],
    ) -> str:
        raise CopilotProviderUnavailableError(
            "Amazon Bedrock is not configured in this environment. "
            "Set AWS credentials and BEDROCK_MODEL_ID to enable live AI responses."
        )


def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    if settings.is_bedrock_configured:
        # Phase 6 will swap in BedrockConverseProvider here without changing API routers.
        return UnavailableProvider()
    return UnavailableProvider()


def get_allowlisted_tools() -> list[str]:
    return [
        "get_dashboard_summary",
        "get_top_delay_states",
        "get_seller_rankings_summary",
        "get_demand_forecast_summary",
    ]


def gather_grounded_context(db: Session, prompt: str) -> dict[str, Any]:
    """Retrieve safe, typed, read-only metrics from allowlisted backend services."""
    q = prompt.lower()
    context: dict[str, Any] = {}
    if any(k in q for k in ("order", "revenue", "kpi", "delay", "summary", "overall", "report")):
        context["get_dashboard_summary"] = get_dashboard_summary(db)
    if any(k in q for k in ("state", "delay", "region", "shipment", "delivery")):
        context["get_top_delay_states"] = get_state_delivery_stats(db)[:5]
    if any(k in q for k in ("seller", "vendor", "rank", "worst", "best")):
        context["get_seller_rankings_summary"] = list_sellers(
            db, page=1, page_size=5, min_orders=20, sort_by="reliability_score", sort_dir="asc"
        )["items"]
    if any(k in q for k in ("demand", "forecast", "category", "inventory", "stock")):
        fc = get_demand_forecaster().forecasts
        sub = fc.loc[fc["horizon_step"] <= 4]
        top_cats = (
            sub.groupby("category_name_en")["predicted"]
            .sum()
            .sort_values(ascending=False)
            .head(5)
            .round(1)
            .to_dict()
        )
        context["get_demand_forecast_summary"] = {
            "horizon": "30d (4 weeks)",
            "top5_categories_predicted_units": top_cats,
        }
    if not context:
        context["get_dashboard_summary"] = get_dashboard_summary(db)
    return context
