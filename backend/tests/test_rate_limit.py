"""Phase 9B Step 1 tests for production-safe per-client IP API rate limiting."""

from collections.abc import Generator

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.rate_limit import (
    SlidingWindowRateLimiter,
    classify_rate_limit_bucket,
    resolve_client_ip,
)
from app.db.base import Base
from app.db.dependencies import get_db
from app.main import create_app


def _make_isolated_app(
    *,
    window_seconds: int = 60,
    default_limit: int = 3,
    compute_limit: int = 2,
    assistant_limit: int = 2,
    trust_proxy_headers: bool = False,
    trusted_proxy_hops: int = 1,
    trusted_proxy_cidrs: list[str] | None = None,
    cors_origins: list[str] | None = None,
    enabled: bool = True,
) -> tuple[TestClient, sessionmaker[Session]]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    settings = Settings(
        _env_file=None,
        rate_limit_enabled=enabled,
        rate_limit_window_seconds=window_seconds,
        rate_limit_default_per_window=default_limit,
        rate_limit_compute_per_window=compute_limit,
        rate_limit_assistant_per_window=assistant_limit,
        rate_limit_trust_proxy_headers=trust_proxy_headers,
        rate_limit_trusted_proxy_hops=trusted_proxy_hops,
        rate_limit_trusted_proxy_cidrs=trusted_proxy_cidrs or [],
        cors_origins=cors_origins or ["http://localhost:3000"],
        ai_api_key=None,
    )
    application = create_app(settings_override=settings)

    def override_get_db() -> Generator[Session, None, None]:
        with SessionLocal() as session:
            yield session

    application.dependency_overrides[get_db] = override_get_db
    application.dependency_overrides[get_settings] = lambda: settings
    return TestClient(application), SessionLocal


def test_rate_limit_config_defaults_and_env_overrides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify centralized rate-limit defaults and environment variable overrides."""
    defaults = Settings(_env_file=None)
    assert defaults.rate_limit_enabled is True
    assert defaults.rate_limit_window_seconds == 60
    assert defaults.rate_limit_default_per_window == 60
    assert defaults.rate_limit_compute_per_window == 30
    assert defaults.rate_limit_assistant_per_window == 10
    assert defaults.rate_limit_trust_proxy_headers is False
    assert defaults.rate_limit_trusted_proxy_hops == 1
    assert defaults.rate_limit_trusted_proxy_cidrs == []

    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_WINDOW_SECONDS", "120")
    monkeypatch.setenv("RATE_LIMIT_DEFAULT_PER_WINDOW", "100")
    monkeypatch.setenv("RATE_LIMIT_COMPUTE_PER_WINDOW", "40")
    monkeypatch.setenv("RATE_LIMIT_ASSISTANT_PER_WINDOW", "5")
    monkeypatch.setenv("RATE_LIMIT_TRUST_PROXY_HEADERS", "true")
    monkeypatch.setenv("RATE_LIMIT_TRUSTED_PROXY_HOPS", "2")
    monkeypatch.setenv("RATE_LIMIT_TRUSTED_PROXY_CIDRS", "10.0.0.0/8,172.16.0.0/12")

    overridden = Settings(_env_file=None)
    assert overridden.rate_limit_window_seconds == 120
    assert overridden.rate_limit_default_per_window == 100
    assert overridden.rate_limit_compute_per_window == 40
    assert overridden.rate_limit_assistant_per_window == 5
    assert overridden.rate_limit_trust_proxy_headers is True
    assert overridden.rate_limit_trusted_proxy_hops == 2
    assert overridden.rate_limit_trusted_proxy_cidrs == ["10.0.0.0/8", "172.16.0.0/12"]


def test_bucket_classification_and_exemptions() -> None:
    """Verify strict assistant bucket, compute bucket, default bucket, and probe exemptions."""
    assert classify_rate_limit_bucket(method="OPTIONS", path="/api/v1/assistant/chat", api_v1_prefix="/api/v1") is None
    assert classify_rate_limit_bucket(method="GET", path="/health", api_v1_prefix="/api/v1") is None
    assert classify_rate_limit_bucket(method="GET", path="/health/live", api_v1_prefix="/api/v1") is None
    assert classify_rate_limit_bucket(method="POST", path="/api/v1/assistant/chat", api_v1_prefix="/api/v1") == "assistant"
    assert classify_rate_limit_bucket(method="POST", path="/api/v1/assistant/chat/", api_v1_prefix="/api/v1") == "assistant"
    assert classify_rate_limit_bucket(method="POST", path="/api/v1/cost-estimates", api_v1_prefix="/api/v1") == "compute"
    assert classify_rate_limit_bucket(method="POST", path="/api/v1/comparisons/facilities", api_v1_prefix="/api/v1") == "compute"
    assert classify_rate_limit_bucket(method="GET", path="/api/v1/search/suggestions", api_v1_prefix="/api/v1") == "compute"
    assert classify_rate_limit_bucket(method="GET", path="/api/v1/meta/summary", api_v1_prefix="/api/v1") == "compute"
    assert classify_rate_limit_bucket(method="GET", path="/api/v1/facilities", api_v1_prefix="/api/v1") == "default"
    assert classify_rate_limit_bucket(method="GET", path="/api/v1/unknown", api_v1_prefix="/api/v1") == "default"


def test_requests_within_limit_succeed_and_exceeding_returns_contract_429() -> None:
    """Verify standard 429 ErrorResponse envelope, Retry-After, X-Request-ID, and CORS headers."""
    client, _ = _make_isolated_app(default_limit=3, compute_limit=2, assistant_limit=2)

    headers = {"Origin": "http://localhost:3000", "X-Request-ID": "req_rl_check_001"}
    r1 = client.get("/api/v1/facilities", headers=headers)
    r2 = client.get("/api/v1/facilities", headers=headers)
    r3 = client.get("/api/v1/facilities", headers=headers)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r3.status_code == 200
    assert r1.headers["x-ratelimit-limit"] == "3"
    assert r1.headers["x-ratelimit-remaining"] == "2"
    assert r3.headers["x-ratelimit-remaining"] == "0"
    assert r3.headers["x-request-id"] == "req_rl_check_001"

    r4 = client.get("/api/v1/facilities", headers=headers)
    assert r4.status_code == 429
    assert r4.headers["x-request-id"] == "req_rl_check_001"
    assert int(r4.headers["retry-after"]) >= 1
    assert r4.headers["x-ratelimit-remaining"] == "0"
    assert r4.headers["access-control-allow-origin"] == "http://localhost:3000"

    body = r4.json()
    assert body["error"]["code"] == "RATE_LIMIT_EXCEEDED"
    assert body["error"]["request_id"] == "req_rl_check_001"
    assert body["error"]["details"]["limit"] == 3
    assert body["error"]["details"]["window_seconds"] == 60
    assert body["error"]["details"]["retry_after_seconds"] >= 1

    # Health probes remain unaffected even when default bucket is exhausted
    assert client.get("/health/live").status_code == 200


def test_stricter_assistant_limit_and_invalid_requests_cannot_bypass() -> None:
    """Verify POST /api/v1/assistant/chat enforces stricter limit including invalid 422/404 requests."""
    client, _ = _make_isolated_app(default_limit=5, compute_limit=4, assistant_limit=2)

    # First assistant call: invalid body (422) still consumes bucket
    a1 = client.post("/api/v1/assistant/chat", json={"message": "x"})
    assert a1.status_code == 422
    assert a1.headers["x-ratelimit-limit"] == "2"
    assert a1.headers["x-ratelimit-remaining"] == "1"

    # Second assistant call: unconfigured provider (503) consumes remaining slot
    a2 = client.post("/api/v1/assistant/chat", json={"message": "Find hospitals"})
    assert a2.status_code == 503
    assert a2.headers["x-ratelimit-remaining"] == "0"

    # Third assistant call: blocked with 429 even though payload is invalid
    a3 = client.post("/api/v1/assistant/chat", json={"message": "x"})
    assert a3.status_code == 429
    assert a3.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"

    # Invalid 404 requests also consume default bucket and cannot bypass
    for _ in range(5):
        assert client.get("/api/v1/nonexistent").status_code == 404
    blocked = client.get("/api/v1/nonexistent")
    assert blocked.status_code == 429


def test_independent_clients_and_proxy_header_spoofing_protection() -> None:
    """Verify distinct clients are isolated and untrusted/spoofed X-Forwarded-For headers are ignored."""
    # 1. Default trust_proxy_headers=False ignores X-Forwarded-For spoofing completely
    client_no_trust, _ = _make_isolated_app(default_limit=2, trust_proxy_headers=False)
    assert client_no_trust.get("/api/v1/facilities", headers={"X-Forwarded-For": "198.51.100.1"}).status_code == 200
    assert client_no_trust.get("/api/v1/facilities", headers={"X-Forwarded-For": "198.51.100.2"}).status_code == 200
    assert client_no_trust.get("/api/v1/facilities", headers={"X-Forwarded-For": "198.51.100.3"}).status_code == 429

    # 2. With trust_proxy_headers=True and hops=1, right-most proxy-appended IP isolates clients
    # while leftmost spoofed IP rotation cannot bypass the limit
    client_proxy, _ = _make_isolated_app(
        default_limit=2,
        trust_proxy_headers=True,
        trusted_proxy_hops=1,
    )
    assert client_proxy.get("/api/v1/facilities", headers={"X-Forwarded-For": "1.1.1.1, 203.0.113.10"}).status_code == 200
    assert client_proxy.get("/api/v1/facilities", headers={"X-Forwarded-For": "9.9.9.9, 203.0.113.10"}).status_code == 200
    assert client_proxy.get("/api/v1/facilities", headers={"X-Forwarded-For": "8.8.8.8, 203.0.113.10"}).status_code == 429

    # Different real client IP gets its own independent window
    assert client_proxy.get("/api/v1/facilities", headers={"X-Forwarded-For": "203.0.113.20"}).status_code == 200

    # 3. Direct unit check for trusted_proxy_cidrs rejecting untrusted direct peer
    scope_untrusted = {
        "client": ("198.51.100.99", 54321),
        "headers": [(b"x-forwarded-for", b"203.0.113.55")],
    }
    import ipaddress

    assert (
        resolve_client_ip(
            scope_untrusted,
            trust_proxy_headers=True,
            trusted_proxy_hops=1,
            trusted_proxy_networks=(ipaddress.ip_network("10.0.0.0/8"),),
        )
        == "198.51.100.99"
    )
    scope_trusted = {
        "client": ("10.0.0.5", 54321),
        "headers": [(b"x-forwarded-for", b"1.2.3.4, 203.0.113.55")],
    }
    assert (
        resolve_client_ip(
            scope_trusted,
            trust_proxy_headers=True,
            trusted_proxy_hops=1,
            trusted_proxy_networks=(ipaddress.ip_network("10.0.0.0/8"),),
        )
        == "203.0.113.55"
    )


def test_limiter_memory_bound_eviction() -> None:
    """Verify tracked client entry count never exceeds max_tracked_clients."""
    limiter = SlidingWindowRateLimiter(
        window_seconds=60,
        default_limit=5,
        compute_limit=5,
        assistant_limit=5,
        max_tracked_clients=10,
    )
    for idx in range(25):
        decision = limiter.check(bucket="default", client_key=f"192.0.2.{idx}")
        assert decision.allowed is True
    assert limiter.tracked_entry_count <= 10
