"""Comprehensive Phase 4 integration tests against real PostgreSQL and Phase 3 ML artifacts."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.session import get_engine
from app.main import app
from app.models import (
    AuditLog,
    CopilotConversation,
    ForecastRun,
    InventoryScenario,
    PredictionLog,
    ReportGeneration,
    RevokedToken,
    Role,
    User,
)

client = TestClient(app)


@pytest.fixture(scope="module")
def auth_tokens() -> dict[str, str]:
    """Create temporary admin, analyst, and viewer users, yield JWTs, then clean up."""
    engine = get_engine()
    suffix = uuid.uuid4().hex[:8]
    created_ids: list[uuid.UUID] = []
    tokens: dict[str, str] = {}

    with Session(engine) as session:
        roles = {r.name: r.id for r in session.execute(select(Role)).scalars().all()}
        for role_name in ("admin", "analyst", "viewer"):
            email = f"pytest_{role_name}_{suffix}@example.com"
            user = User(
                email=email,
                full_name=f"Pytest {role_name.title()}",
                password_hash=hash_password("TestPass123!"),
                role_id=roles[role_name],
                is_active=True,
            )
            session.add(user)
            session.flush()
            created_ids.append(user.id)
            tok, _, _ = create_access_token(subject=str(user.id), role=role_name, email=email)
            tokens[role_name] = tok
            tokens[f"{role_name}_email"] = email
        session.commit()

    yield tokens

    # Cleanup all synthetic records created by this test module.
    with Session(engine) as session:
        for uid in created_ids:
            for model, col in (
                (ForecastRun, ForecastRun.requested_by),
                (PredictionLog, PredictionLog.requested_by),
                (InventoryScenario, InventoryScenario.created_by),
                (ReportGeneration, ReportGeneration.requested_by),
                (CopilotConversation, CopilotConversation.user_id),
                (AuditLog, AuditLog.user_id),
            ):
                for row in session.execute(select(model).where(col == uid)).scalars().all():
                    session.delete(row)
        session.flush()
        for uid in created_ids:
            u = session.get(User, uid)
            if u is not None:
                session.delete(u)
        session.commit()


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_unauthenticated_access_rejected() -> None:
    r = client.get("/api/v1/dashboard/summary")
    assert r.status_code == 401


def test_auth_register_login_me_logout_cycle() -> None:
    email = f"pytest_reg_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Self Registered", "password": "StrongPassword1!"},
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["user"]["role"] == "viewer"
    tok = data["access_token"]
    uid = uuid.UUID(data["user"]["id"])

    try:
        me = client.get("/api/v1/auth/me", headers=_hdr(tok))
        assert me.status_code == 200
        assert me.json()["email"] == email

        login = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "StrongPassword1!"},
        )
        assert login.status_code == 200

        out = client.post("/api/v1/auth/logout", headers=_hdr(tok))
        assert out.status_code == 200

        # Revoked token must now be rejected.
        me_after = client.get("/api/v1/auth/me", headers=_hdr(tok))
        assert me_after.status_code == 401
    finally:
        with Session(get_engine()) as session:
            for row in session.execute(select(AuditLog).where(AuditLog.user_id == uid)).scalars():
                session.delete(row)
            session.flush()
            u = session.get(User, uid)
            if u is not None:
                session.delete(u)
            for rt in session.execute(select(RevokedToken)).scalars():
                session.delete(rt)
            session.commit()


def test_rbac_enforcement_across_roles(auth_tokens: dict[str, str]) -> None:
    # Viewer cannot access pipeline monitoring, user management, inventory sim, or reports.
    assert (
        client.get("/api/v1/pipeline/latest", headers=_hdr(auth_tokens["viewer"])).status_code
        == 403
    )
    assert (
        client.get("/api/v1/pipeline/latest", headers=_hdr(auth_tokens["analyst"])).status_code
        == 403
    )
    assert (
        client.get("/api/v1/pipeline/latest", headers=_hdr(auth_tokens["admin"])).status_code
        == 200
    )

    assert client.get("/api/v1/auth/users", headers=_hdr(auth_tokens["analyst"])).status_code == 403
    assert client.get("/api/v1/auth/users", headers=_hdr(auth_tokens["admin"])).status_code == 200

    assert (
        client.post(
            "/api/v1/inventory/simulate",
            headers=_hdr(auth_tokens["viewer"]),
            json={"current_stock": 100, "avg_daily_demand": 5, "lead_time_days": 7},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/reports/generate",
            headers=_hdr(auth_tokens["viewer"]),
            json={"report_type": "executive", "format": "csv"},
        ).status_code
        == 403
    )


def test_register_ignores_role_override_and_defaults_to_viewer() -> None:
    email = f"pytest_norole_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Attempted Admin",
            "password": "StrongPassword1!",
            "role": "admin",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["user"]["role"] == "viewer"
    uid = uuid.UUID(data["user"]["id"])

    with Session(get_engine()) as session:
        for row in session.execute(select(AuditLog).where(AuditLog.user_id == uid)).scalars():
            session.delete(row)
        session.flush()
        u = session.get(User, uid)
        if u is not None:
            session.delete(u)
        session.commit()


def test_admin_user_role_management_and_self_guard(auth_tokens: dict[str, str]) -> None:
    admin_me = client.get("/api/v1/auth/me", headers=_hdr(auth_tokens["admin"])).json()
    viewer_me = client.get("/api/v1/auth/me", headers=_hdr(auth_tokens["viewer"])).json()
    analyst_me = client.get("/api/v1/auth/me", headers=_hdr(auth_tokens["analyst"])).json()

    # Non-admins cannot promote themselves or modify any user role.
    self_promote_viewer = client.patch(
        f"/api/v1/auth/users/{viewer_me['id']}",
        headers=_hdr(auth_tokens["viewer"]),
        json={"role": "admin"},
    )
    assert self_promote_viewer.status_code == 403

    self_promote_analyst = client.patch(
        f"/api/v1/auth/users/{analyst_me['id']}",
        headers=_hdr(auth_tokens["analyst"]),
        json={"role": "admin"},
    )
    assert self_promote_analyst.status_code == 403

    # Admin cannot change their own role or deactivate themselves.
    admin_self_demote = client.patch(
        f"/api/v1/auth/users/{admin_me['id']}",
        headers=_hdr(auth_tokens["admin"]),
        json={"role": "viewer"},
    )
    assert admin_self_demote.status_code == 403

    admin_self_deactivate = client.patch(
        f"/api/v1/auth/users/{admin_me['id']}",
        headers=_hdr(auth_tokens["admin"]),
        json={"role": "admin", "is_active": False},
    )
    assert admin_self_deactivate.status_code == 403

    # Admin can promote and demote another user across viewer -> analyst -> admin -> viewer.
    for target_role in ("analyst", "admin", "viewer"):
        res = client.patch(
            f"/api/v1/auth/users/{viewer_me['id']}",
            headers=_hdr(auth_tokens["admin"]),
            json={"role": target_role},
        )
        assert res.status_code == 200
        assert res.json()["role"] == target_role


def test_cannot_demote_or_deactivate_last_active_admin() -> None:
    from unittest.mock import MagicMock

    from fastapi import HTTPException
    from starlette.requests import Request

    from app.api.v1.auth import update_user_role
    from app.core.deps import AuthenticatedUser
    from app.schemas.auth import UpdateUserRoleRequest

    target_id = uuid.uuid4()
    actor_id = uuid.uuid4()
    fake_user = User(
        id=target_id,
        email="sole_admin@example.com",
        full_name="Sole Admin",
        password_hash="hashed",
        role_id=1,
        is_active=True,
    )

    first_result = MagicMock()
    first_result.first.return_value = (fake_user, "admin")
    second_result = MagicMock()
    second_result.all.return_value = [(target_id, "admin")]

    fake_db = MagicMock()
    fake_db.execute.side_effect = [first_result, second_result]

    actor = AuthenticatedUser(
        id=actor_id,
        email="other_admin@example.com",
        full_name="Other Admin",
        role="admin",
        jti="jti-test",
        token_exp_ts=9999999999,
    )
    fake_request = Request({"type": "http", "method": "PATCH", "path": "/", "headers": []})

    with pytest.raises(HTTPException) as exc_demote:
        update_user_role(
            user_id=target_id,
            payload=UpdateUserRoleRequest(role="analyst"),
            request=fake_request,
            admin=actor,
            db=fake_db,
        )
    assert exc_demote.value.status_code == 409

    fake_db.execute.side_effect = [first_result, second_result]
    with pytest.raises(HTTPException) as exc_deactivate:
        update_user_role(
            user_id=target_id,
            payload=UpdateUserRoleRequest(role="admin", is_active=False),
            request=fake_request,
            admin=actor,
            db=fake_db,
        )
    assert exc_deactivate.value.status_code == 409


def test_dashboard_and_shipment_analytics(auth_tokens: dict[str, str]) -> None:
    hdr = _hdr(auth_tokens["viewer"])
    summary = client.get("/api/v1/dashboard/summary", headers=hdr)
    assert summary.status_code == 200
    s = summary.json()
    assert s["total_orders"] == 99252
    assert s["delayed_orders"] == 7824

    trends = client.get("/api/v1/dashboard/trends?granularity=month", headers=hdr)
    assert trends.status_code == 200
    assert len(trends.json()) > 12

    cats = client.get("/api/v1/dashboard/categories?limit=10", headers=hdr)
    assert cats.status_code == 200
    assert len(cats.json()) == 10

    ships = client.get("/api/v1/shipments?page=1&page_size=5&delayed_only=true", headers=hdr)
    assert ships.status_code == 200
    body = ships.json()
    assert body["total"] == 7824
    assert len(body["items"]) == 5
    oid = body["items"][0]["order_id"]

    detail = client.get(f"/api/v1/shipments/{oid}", headers=hdr)
    assert detail.status_code == 200
    assert detail.json()["order_id"] == oid

    assert client.get("/api/v1/shipments/stats/status", headers=hdr).status_code == 200
    assert client.get("/api/v1/shipments/stats/by-state", headers=hdr).status_code == 200
    assert client.get("/api/v1/shipments/stats/delivery-time", headers=hdr).status_code == 200


def test_seller_intelligence_endpoints(auth_tokens: dict[str, str]) -> None:
    hdr = _hdr(auth_tokens["viewer"])
    meth = client.get("/api/v1/sellers/methodology", headers=hdr)
    assert meth.status_code == 200
    assert meth.json()["entity_type"] == "marketplace_seller"

    sellers = client.get("/api/v1/sellers?page=1&page_size=5&min_orders=10", headers=hdr)
    assert sellers.status_code == 200
    assert len(sellers.json()["items"]) == 5
    sid = sellers.json()["items"][0]["seller_id"]

    detail = client.get(f"/api/v1/sellers/{sid}", headers=hdr)
    assert detail.status_code == 200
    assert detail.json()["seller_id"] == sid
    assert len(detail.json()["monthly_trend"]) >= 1

    geo = client.get("/api/v1/sellers/geo", headers=hdr)
    assert geo.status_code == 200
    assert len(geo.json()) > 10


def test_real_demand_forecast_integration(auth_tokens: dict[str, str]) -> None:
    hdr = _hdr(auth_tokens["analyst"])
    cats = client.get("/api/v1/forecasts/categories", headers=hdr)
    assert cats.status_code == 200
    assert len(cats.json()) == 74

    gen = client.post(
        "/api/v1/forecasts/generate",
        headers=hdr,
        json={"horizon": "30d", "categories": ["bed_bath_table", "health_beauty"], "persist": True},
    )
    assert gen.status_code == 200
    fc = gen.json()
    assert fc["granularity"] == "weekly_category"
    assert fc["horizon_weeks"] == 4
    assert len(fc["weekly_series"]) == 8
    assert fc["run_id"] is not None

    rows = client.get(f"/api/v1/forecasts/history/{fc['run_id']}", headers=hdr)
    assert rows.status_code == 200
    assert len(rows.json()) == 8

    bad = client.post(
        "/api/v1/forecasts/generate",
        headers=hdr,
        json={"horizon": "30d", "categories": ["nonexistent_cat"]},
    )
    assert bad.status_code == 422


def test_real_delivery_prediction_and_schema_validation(auth_tokens: dict[str, str]) -> None:
    hdr = _hdr(auth_tokens["analyst"])
    valid_payload = {
        "order_id": "pytest_order_001",
        "purchase_month": 3,
        "purchase_quarter": 1,
        "purchase_dayofweek": 2,
        "purchase_hour": 14,
        "purchase_is_weekend": 0,
        "primary_category_en": "bed_bath_table",
        "customer_state": "RJ",
        "primary_seller_state": "SP",
        "is_same_state": 0,
        "haversine_distance_km": 357.0,
        "item_count": 1,
        "distinct_sellers": 1,
        "distinct_products": 1,
        "total_price": 120.0,
        "total_freight_value": 18.5,
        "freight_ratio": 0.154,
        "total_weight_g": 800.0,
        "total_volume_cm3": 4000.0,
        "avg_photos_qty": 2.0,
        "payment_value_total": 138.5,
        "max_installments": 3,
        "primary_payment_type": "credit_card",
        "estimated_days": 15.0,
        "seller_prior_delivered_count": 25,
        "seller_prior_delayed_count": 4,
        "seller_prior_delay_rate": 0.16,
        "include_shap": True,
    }
    pred = client.post("/api/v1/predictions/delivery", headers=hdr, json=valid_payload)
    assert pred.status_code == 200
    body = pred.json()
    assert 0.0 <= body["delay_probability"] <= 1.0
    assert body["risk_level"] in ("Low", "Medium", "High")
    assert body["model_version"] == "1"
    assert len(body["shap_top_factors"]) == 8

    # Reject forbidden post-delivery leakage field explicitly (extra="forbid").
    leaked_payload = {**valid_payload, "delivered_customer_ts": "2018-04-01T00:00:00Z"}
    bad = client.post("/api/v1/predictions/delivery", headers=hdr, json=leaked_payload)
    assert bad.status_code == 422


def test_inventory_simulation_save_and_delete(auth_tokens: dict[str, str]) -> None:
    hdr = _hdr(auth_tokens["analyst"])
    sim = client.post(
        "/api/v1/inventory/simulate",
        headers=hdr,
        json={
            "scenario_name": "Pytest Restock",
            "category_name_en": "bed_bath_table",
            "current_stock": 250,
            "use_forecast_demand": True,
            "lead_time_days": 10,
            "safety_stock_days": 5,
            "planning_period_days": 30,
            "save": True,
        },
    )
    assert sim.status_code == 200
    body = sim.json()
    assert body["is_simulated"] is True
    assert body["demand_source"] == "xgboost_30d_forecast"
    assert body["reorder_point"] > 0

    sid = body["id"]
    listed = client.get("/api/v1/inventory/scenarios", headers=hdr)
    assert any(item["id"] == sid for item in listed.json())

    deleted = client.delete(f"/api/v1/inventory/scenarios/{sid}", headers=hdr)
    assert deleted.status_code == 204


def test_csv_and_pdf_reports(auth_tokens: dict[str, str]) -> None:
    hdr = _hdr(auth_tokens["analyst"])
    r_csv = client.post(
        "/api/v1/reports/generate",
        headers=hdr,
        json={"report_type": "executive", "format": "csv"},
    )
    assert r_csv.status_code == 200
    assert r_csv.headers["content-type"].startswith("text/csv")
    assert b"total_orders" in r_csv.content

    r_pdf = client.post(
        "/api/v1/reports/generate",
        headers=hdr,
        json={"report_type": "seller_performance", "format": "pdf", "limit": 20},
    )
    assert r_pdf.status_code == 200
    assert r_pdf.headers["content-type"] == "application/pdf"
    assert r_pdf.content.startswith(b"%PDF")

    hist = client.get("/api/v1/reports/history", headers=hdr)
    assert hist.status_code == 200
    assert len(hist.json()) >= 2


def test_pipeline_monitoring_and_models_admin_only(auth_tokens: dict[str, str]) -> None:
    hdr = _hdr(auth_tokens["admin"])
    counts = client.get("/api/v1/pipeline/table-counts", headers=hdr)
    assert counts.status_code == 200
    assert counts.json()["orders"] == 99252

    dq = client.get("/api/v1/pipeline/quality-report", headers=hdr)
    assert dq.status_code == 200
    assert dq.json()["overall_status"] == "PASSED"

    models = client.get("/api/v1/models", headers=hdr)
    assert models.status_code == 200
    assert len(models.json()) == 2
    mid = models.json()[0]["id"]

    metrics = client.get(f"/api/v1/models/{mid}/metrics", headers=hdr)
    assert metrics.status_code == 200
    assert len(metrics.json()) > 10


def test_copilot_foundation_reports_unavailable_honestly(auth_tokens: dict[str, str]) -> None:
    from unittest.mock import patch

    from app.services.copilot_service import UnavailableProvider

    hdr = _hdr(auth_tokens["viewer"])
    st = client.get("/api/v1/copilot/status", headers=hdr)
    assert st.status_code == 200
    assert st.json()["provider"] in ("gemini", "unavailable")
    assert "get_dashboard_kpis" in st.json()["available_tools"]

    with patch("app.api.v1.copilot.get_llm_provider", return_value=UnavailableProvider()):
        chat = client.post(
            "/api/v1/copilot/chat",
            headers=hdr,
            json={"message": "Which states have the highest delivery delay rates?"},
        )
    assert chat.status_code == 503
    assert "no ai provider is configured" in chat.json()["error"]["message"].lower()

    convs = client.get("/api/v1/copilot/conversations", headers=hdr)
    assert convs.status_code == 200
    assert len(convs.json()) >= 1
