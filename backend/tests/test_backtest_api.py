"""Backend API tests for demand backtesting endpoints, authorization, and validation."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.db.session import get_engine
from app.main import app
from app.models import Role, User

client = TestClient(app)


@pytest.fixture(scope="module")
def role_tokens() -> dict[str, str]:
    engine = get_engine()
    suffix = uuid.uuid4().hex[:8]
    created_ids: list[uuid.UUID] = []
    tokens: dict[str, str] = {}
    with Session(engine) as session:
        roles = {r.name: r.id for r in session.execute(select(Role)).scalars().all()}
        for role_name in ("admin", "analyst", "viewer"):
            email = f"bt_{role_name}_{suffix}@example.com"
            u = User(
                email=email,
                full_name=f"BT {role_name}",
                password_hash=hash_password("TestPass123!"),
                role_id=roles[role_name],
                is_active=True,
            )
            session.add(u)
            session.flush()
            created_ids.append(u.id)
            tok, _, _ = create_access_token(subject=str(u.id), role=role_name, email=email)
            tokens[role_name] = tok
        session.commit()
    yield tokens
    with Session(engine) as session:
        for uid in created_ids:
            u = session.get(User, uid)
            if u is not None:
                session.delete(u)
        session.commit()


def _hdr(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_backtest_requires_authentication() -> None:
    assert client.get("/api/v1/forecasts/backtest/options").status_code == 401
    assert (
        client.get("/api/v1/forecasts/backtest?cutoff_date=2018-05-21&horizon=30d").status_code
        == 401
    )


def test_backtest_accessible_to_all_authenticated_roles(role_tokens: dict[str, str]) -> None:
    for role_name in ("viewer", "analyst", "admin"):
        opts = client.get(
            "/api/v1/forecasts/backtest/options", headers=_hdr(role_tokens[role_name])
        )
        assert opts.status_code == 200
        body = opts.json()
        assert body["dataset_span"]["last_complete_week"] == "2018-08-20"
        assert "2018-08-27" in body["dataset_span"]["excluded_incomplete_weeks"]

        ev = client.get(
            "/api/v1/forecasts/backtest",
            headers=_hdr(role_tokens[role_name]),
            params={"cutoff_date": "2018-05-21", "horizon": "30d"},
        )
        assert ev.status_code == 200
        data = ev.json()
        assert data["metric_scope"] == "all_categories_panel"
        assert data["metrics"]["n_observations"] == 74 * 4
        assert data["metrics"]["normalized_score"] is not None
        assert data["metrics"]["baseline_wape"] is not None
        assert data["overall_model_metrics"] is not None


def test_backtest_category_specific_and_horizon_validation(role_tokens: dict[str, str]) -> None:
    hdr = _hdr(role_tokens["viewer"])

    cat_res = client.get(
        "/api/v1/forecasts/backtest",
        headers=hdr,
        params={"cutoff_date": "2018-05-21", "horizon": "90d", "category": "bed_bath_table"},
    )
    assert cat_res.status_code == 200
    data = cat_res.json()
    assert data["metric_scope"] == "category:bed_bath_table"
    assert data["metrics"]["n_observations"] == 13
    eval_points = [p for p in data["series"] if p["segment"] == "eval"]
    assert len(eval_points) == 13
    assert all(p["week_start_date"] > "2018-05-21" for p in eval_points)
    assert all(p["week_start_date"] <= "2018-08-20" for p in eval_points)

    # Cannot evaluate 90d (13w) beyond available actual data (2018-07-23 only has 4w left).
    too_far = client.get(
        "/api/v1/forecasts/backtest",
        headers=hdr,
        params={"cutoff_date": "2018-07-23", "horizon": "90d"},
    )
    assert too_far.status_code == 422

    # Unknown cutoff or category rejected cleanly.
    bad_cutoff = client.get(
        "/api/v1/forecasts/backtest",
        headers=hdr,
        params={"cutoff_date": "2018-08-27", "horizon": "7d"},
    )
    assert bad_cutoff.status_code == 422

    bad_cat = client.get(
        "/api/v1/forecasts/backtest",
        headers=hdr,
        params={"cutoff_date": "2018-05-21", "horizon": "30d", "category": "nonexistent_cat"},
    )
    assert bad_cat.status_code == 422


def test_backtest_missing_artifact_error_does_not_leak_commands(tmp_path) -> None:
    from app.services.backtest_service import DemandBacktestService

    with pytest.raises(FileNotFoundError) as exc:
        DemandBacktestService(artifacts_dir=tmp_path)
    msg = str(exc.value)
    assert "python" not in msg.lower()
    assert str(tmp_path) not in msg
    assert "temporarily unavailable" in msg.lower()
