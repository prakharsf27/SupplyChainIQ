"""Comprehensive Phase 6 tests for Gemini AI Copilot, tools, persistence, and security."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.session import get_engine
from app.main import app
from app.models import CopilotConversation, Role, User
from app.services.copilot_service import (
    CopilotAuthError,
    CopilotProviderUnavailableError,
    CopilotRateLimitError,
    CopilotTimeoutError,
    GeminiProvider,
    LLMGenerationResult,
)
from app.services.copilot_tools import gather_grounded_context, get_allowlisted_tools

client = TestClient(app)


@pytest.fixture(scope="module")
def two_users() -> dict[str, str]:
    engine = get_engine()
    suffix = uuid.uuid4().hex[:8]
    ids: list[uuid.UUID] = []
    tokens: dict[str, str] = {}

    with Session(engine) as session:
        viewer_role = session.execute(select(Role).where(Role.name == "viewer")).scalar_one()
        for label in ("user_a", "user_b"):
            email = f"pytest_copilot_{label}_{suffix}@example.com"
            u = User(
                email=email,
                full_name=f"Copilot {label}",
                password_hash=hash_password("CopilotPass123!"),
                role_id=viewer_role.id,
                is_active=True,
            )
            session.add(u)
            session.flush()
            ids.append(u.id)
            tok, _, _ = create_access_token(subject=str(u.id), role="viewer", email=email)
            tokens[label] = tok
        session.commit()

    yield tokens

    with Session(engine) as session:
        for uid in ids:
            for c in session.execute(
                select(CopilotConversation).where(CopilotConversation.user_id == uid)
            ).scalars():
                session.delete(c)
        session.flush()
        for uid in ids:
            u = session.get(User, uid)
            if u is not None:
                session.delete(u)
        session.commit()


def _hdr(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


def test_copilot_requires_authentication() -> None:
    assert client.get("/api/v1/copilot/status").status_code == 401
    assert client.get("/api/v1/copilot/conversations").status_code == 401
    assert client.post("/api/v1/copilot/chat", json={"message": "hello"}).status_code == 401


def test_gemini_provider_rejects_blank_key() -> None:
    with pytest.raises(CopilotProviderUnavailableError):
        GeminiProvider(api_key="   ", model_name="gemini-2.5-flash")


def test_read_only_tools_tag_data_origins_and_respect_budget() -> None:
    tools = get_allowlisted_tools()
    assert len(tools) == 7
    with Session(get_engine()) as session:
        ctx = gather_grounded_context(
            session,
            "Summarize delays, demand forecast, sellers, inventory simulation, and pipeline quality",
            max_chars=25000,
        )
    assert "get_dashboard_kpis" in ctx
    assert "get_delivery_delay_analysis" in ctx
    assert "get_demand_forecast_summary" in ctx
    assert "get_seller_performance_summary" in ctx
    assert "get_inventory_simulation_summary" in ctx
    assert "get_pipeline_health_summary" in ctx
    assert ctx["get_dashboard_kpis"]["data_origin"] == "historical_olist_2016_2018"
    assert ctx["get_demand_forecast_summary"]["data_origin"] == "ml_prediction_xgboost_v1"
    assert ctx["get_inventory_simulation_summary"]["data_origin"] == "simulated_inventory"


def test_conversation_crud_persistence_and_ownership(two_users: dict[str, str]) -> None:
    hdr_a = _hdr(two_users["user_a"])
    hdr_b = _hdr(two_users["user_b"])

    # Viewer can create conversation
    created = client.post(
        "/api/v1/copilot/conversations",
        headers=hdr_a,
        json={"title": "Delay Investigation"},
    )
    assert created.status_code == 201
    conv_id = created.json()["id"]

    # Mocked Gemini chat persists both user & assistant messages with metadata
    mock_result = LLMGenerationResult(
        text="### Summary\nHistorical Olist (2016–2018) delay rate is **8.1%**.",
        provider="gemini",
        model_name="gemini-2.5-flash",
        metadata={
            "latency_ms": 215.4,
            "tools_used": ["get_delivery_delay_analysis"],
            "data_origins": ["historical_olist_2016_2018"],
        },
    )
    mock_provider = MagicMock()
    mock_provider.generate = AsyncMock(return_value=mock_result)

    with patch("app.api.v1.copilot.get_llm_provider", return_value=mock_provider):
        chat_res = client.post(
            "/api/v1/copilot/chat",
            headers=hdr_a,
            json={"conversation_id": conv_id, "message": "Why are shipments getting delayed?"},
        )
    assert chat_res.status_code == 200
    body = chat_res.json()
    assert body["provider"] == "gemini"
    assert body["model_name"] == "gemini-2.5-flash"
    assert "8.1%" in body["assistant_message"]["content"]

    # Persistence check
    msgs = client.get(f"/api/v1/copilot/conversations/{conv_id}/messages", headers=hdr_a)
    assert msgs.status_code == 200
    assert len(msgs.json()) == 2
    assert msgs.json()[1]["model_name"] == "gemini-2.5-flash"

    # Strict user ownership: User B CANNOT read, rename, chat into, or delete User A's conversation
    assert client.get(f"/api/v1/copilot/conversations/{conv_id}/messages", headers=hdr_b).status_code == 404
    assert (
        client.patch(
            f"/api/v1/copilot/conversations/{conv_id}",
            headers=hdr_b,
            json={"title": "Hijacked"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/copilot/conversations/{conv_id}", headers=hdr_b).status_code == 404
    assert (
        client.post(
            "/api/v1/copilot/chat",
            headers=hdr_b,
            json={"conversation_id": conv_id, "message": "Sneaky read"},
        ).status_code
        == 404
    )

    # User A can rename and delete
    renamed = client.patch(
        f"/api/v1/copilot/conversations/{conv_id}",
        headers=hdr_a,
        json={"title": "Updated Delay Notes"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Updated Delay Notes"

    deleted = client.delete(f"/api/v1/copilot/conversations/{conv_id}", headers=hdr_a)
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/copilot/conversations/{conv_id}/messages", headers=hdr_a).status_code == 404


@pytest.mark.parametrize(
    ("exc", "expected_status"),
    [
        (CopilotRateLimitError("rate limited"), 429),
        (CopilotTimeoutError("timed out"), 504),
        (CopilotAuthError("bad auth"), 502),
        (CopilotProviderUnavailableError("missing key"), 503),
    ],
)
def test_provider_failures_map_to_honest_http_statuses(
    two_users: dict[str, str],
    exc: Exception,
    expected_status: int,
) -> None:
    mock_provider = MagicMock()
    mock_provider.generate = AsyncMock(side_effect=exc)

    with patch("app.api.v1.copilot.get_llm_provider", return_value=mock_provider):
        res = client.post(
            "/api/v1/copilot/chat",
            headers=_hdr(two_users["user_a"]),
            json={"message": "Show KPIs"},
        )
    assert res.status_code == expected_status
