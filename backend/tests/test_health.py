from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_returns_service_metadata() -> None:
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["service"] == "SupplyChainIQ API"
    assert payload["health"] == "/api/v1/health"
    assert "X-Request-ID" in response.headers


def test_liveness_probe() -> None:
    response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "alive"
    assert "timestamp" in payload


def test_health_when_database_connected() -> None:
    with patch(
        "app.api.v1.health.check_database_health",
        return_value=("connected", 1.25, None),
    ):
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["database"] == {
        "status": "connected",
        "latency_ms": 1.25,
        "error": None,
    }
    assert payload["capabilities"]["phase"] == "Phase 8 — Production"
    assert payload["capabilities"]["ai_provider"] in {"gemini", "bedrock", "unavailable"}
    assert "gemini_configured" in payload["capabilities"]
    assert "api_key" not in str(payload).lower()
    assert "uptime_seconds" in payload


def test_health_when_database_disconnected_reports_degraded() -> None:
    with patch(
        "app.api.v1.health.check_database_health",
        return_value=("disconnected", None, "OperationalError: unable to reach PostgreSQL"),
    ):
        response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["database"]["status"] == "disconnected"
    assert payload["database"]["latency_ms"] is None


def test_readiness_returns_200_when_db_connected() -> None:
    with patch(
        "app.api.v1.health.check_database_health",
        return_value=("connected", 0.9, None),
    ):
        response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_readiness_returns_503_when_db_disconnected() -> None:
    with patch(
        "app.api.v1.health.check_database_health",
        return_value=("disconnected", None, "OperationalError: connection refused"),
    ):
        response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"


def test_unknown_route_uses_structured_error_envelope() -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    payload = response.json()
    assert payload["error"]["code"] == "HTTP_404"
    assert payload["error"]["request_id"]
