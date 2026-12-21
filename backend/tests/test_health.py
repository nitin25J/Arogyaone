"""Phase 1 and Phase 2 health, readiness, and middleware tests."""

from fastapi.testclient import TestClient
from pydantic import BaseModel
import pytest

from app.core.config import Settings
from app.main import app, create_app


def test_app_imports_and_starts_successfully(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify the application imports cleanly and runs its ASGI lifespan."""
    monkeypatch.setattr(
        "app.api.v1.endpoints.health.check_database_connectivity",
        lambda: True,
    )
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200


def test_health_endpoint_returns_expected_payload_when_db_connected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify GET /health returns HTTP 200 with Phase 1 fields and database status."""
    monkeypatch.setattr(
        "app.api.v1.endpoints.health.check_database_connectivity",
        lambda: True,
    )
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "application": "Arogyaone API",
        "version": "0.1.0",
        "database": "connected",
    }
    assert "X-Request-ID" in response.headers


def test_health_endpoint_returns_sanitized_503_when_db_disconnected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify GET /health returns sanitized 503 when database connectivity fails."""
    monkeypatch.setattr(
        "app.api.v1.endpoints.health.check_database_connectivity",
        lambda: False,
    )
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 503
    body = response.json()
    assert body == {
        "status": "degraded",
        "application": "Arogyaone API",
        "version": "0.1.0",
        "database": "disconnected",
    }
    assert "postgres" not in response.text.lower()
    assert "password" not in response.text.lower()
    assert "select 1" not in response.text.lower()


def test_liveness_endpoint_returns_phase1_payload() -> None:
    """Verify GET /health/live stays independent of database checks."""
    with TestClient(app) as client:
        response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "application": "Arogyaone API",
        "version": "0.1.0",
    }


def test_swagger_docs_loads() -> None:
    """Verify Swagger UI loads at /docs."""
    with TestClient(app) as client:
        response = client.get("/docs")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "SwaggerUIBundle" in response.text


def test_openapi_schema_loads() -> None:
    """Verify OpenAPI JSON schema loads at /openapi.json with expected metadata."""
    with TestClient(app) as client:
        response = client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == "Arogyaone API"
    assert schema["info"]["version"] == "0.1.0"
    assert "/health" in schema["paths"]
    assert "/health/live" in schema["paths"]


def test_unknown_route_returns_structured_404() -> None:
    """Verify unknown routes return the standardized 404 JSON error envelope."""
    with TestClient(app) as client:
        response = client.get("/nonexistent-route", headers={"X-Request-ID": "req_test_404"})

    assert response.status_code == 404
    body = response.json()
    assert set(body.keys()) == {"error"}
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["error"]["message"] == "The requested resource was not found."
    assert body["error"]["details"] is None
    assert body["error"]["request_id"] == "req_test_404"
    assert response.headers.get("X-Request-ID") == "req_test_404"


def test_validation_error_handling_in_isolated_app() -> None:
    """Verify 422 validation error envelope using an isolated app instance."""

    class IsolatedPayload(BaseModel):
        count: int

    isolated_app = create_app(Settings(environment="test", _env_file=None))

    @isolated_app.post("/_isolated-validation-check")
    async def _isolated_route(payload: IsolatedPayload) -> dict[str, int]:
        return {"count": payload.count}

    prod_paths = {getattr(route, "path", None) for route in app.routes}
    assert "/_isolated-validation-check" not in prod_paths

    with TestClient(isolated_app) as client:
        response = client.post("/_isolated-validation-check", json={"count": "not-an-int"})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["error"]["message"] == "Request validation failed."
    assert isinstance(body["error"]["details"], list)
    assert len(body["error"]["details"]) == 1
    assert body["error"]["details"][0]["loc"] == ["body", "count"]
    assert body["error"]["request_id"].startswith("req_")


def test_unhandled_exception_returns_sanitized_500_in_isolated_app() -> None:
    """Verify unhandled exceptions return a sanitized 500 JSON response without stack traces."""
    isolated_app = create_app(Settings(environment="test", _env_file=None))

    @isolated_app.get("/_isolated-crash-check")
    async def _crash_route() -> None:
        raise RuntimeError("sensitive internal detail must not leak")

    with TestClient(isolated_app, raise_server_exceptions=False) as client:
        response = client.get("/_isolated-crash-check")

    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == "INTERNAL_SERVER_ERROR"
    assert body["error"]["message"] == "An unexpected error occurred."
    assert body["error"]["details"] is None
    assert "sensitive internal detail" not in response.text
    assert "Traceback" not in response.text
    assert body["error"]["request_id"].startswith("req_")


def test_cors_configuration_allows_configured_and_blocks_unknown_origins() -> None:
    """Verify CORS allows configured origins and omits headers for disallowed origins."""
    with TestClient(app) as client:
        allowed_preflight = client.options(
            "/health/live",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert allowed_preflight.status_code == 200
        assert (
            allowed_preflight.headers.get("access-control-allow-origin")
            == "http://localhost:3000"
        )

        allowed_get = client.get(
            "/health/live",
            headers={"Origin": "http://localhost:5173"},
        )
        assert allowed_get.status_code == 200
        assert (
            allowed_get.headers.get("access-control-allow-origin")
            == "http://localhost:5173"
        )

        disallowed_get = client.get(
            "/health/live",
            headers={"Origin": "https://untrusted.example.com"},
        )
        assert disallowed_get.status_code == 200
        assert "access-control-allow-origin" not in disallowed_get.headers
