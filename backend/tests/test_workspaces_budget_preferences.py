"""Comprehensive isolated tests for anonymous workspaces, preferences, and budget planner."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
import io
import logging
from pathlib import Path
import sqlite3

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.logging import StructuredJsonFormatter
from app.db.base import Base
from app.db.dependencies import get_db
from app.db.session import create_db_engine
from app.main import create_app
from app.models import (
    BudgetPlan,
    Hospital,
    PlannedExpense,
    Source,
    Workspace,
    WorkspacePreference,
)
from app.services.workspace_service import hash_workspace_token


BACKEND_DIR = Path(__file__).resolve().parents[1]


def _make_alembic_config(db_url: str, stdout: io.StringIO | None = None) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"), stdout=stdout)
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _seed_minimal_geography(session: Session) -> None:
    """Seed minimal test-only source + hospital rows in isolated temp SQLite DB."""
    session.add(
        Source(
            source_id="SRC_TEST_HOSP",
            source_name="Isolated Test Facilities Source",
            source_type="government_registry",
            pricing_scope=None,
        )
    )
    session.flush()
    session.add_all(
        [
            Hospital(
                hospital_id="HOSP_TEST_1",
                source_serial_no=1,
                hospital_name="Test Bhopal Hospital",
                district="Bhopal",
                state="Madhya Pradesh",
                hospital_type="Public",
                empanelment_type="PMJAY",
                hospital_contact="0000000000",
                application_status="Empaneled",
                specialities_selected="M1",
                current_specialities="M1",
                upgraded_specialities=None,
                onboarded_convergence_scheme=False,
                source_id="SRC_TEST_HOSP",
            ),
            Hospital(
                hospital_id="HOSP_TEST_2",
                source_serial_no=2,
                hospital_name="Test Indore Hospital",
                district="Indore",
                state="Madhya Pradesh",
                hospital_type="Private",
                empanelment_type="Only CGHS",
                hospital_contact="0000000000",
                application_status="Empaneled",
                specialities_selected="S1",
                current_specialities="S1",
                upgraded_specialities="S2",
                onboarded_convergence_scheme=True,
                source_id="SRC_TEST_HOSP",
            ),
        ]
    )
    session.commit()


def _build_sqlite_engine(db_path: Path) -> Engine:
    settings = Settings(
        environment="test",
        database_url=f"sqlite:///{db_path.as_posix()}",
    )
    engine = create_db_engine(settings)

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_conn, _conn_record) -> None:  # type: ignore[no-untyped-def]
        if isinstance(dbapi_conn, sqlite3.Connection):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def _bootstrap_sqlite_at_previous_head(db_path: Path) -> Config:
    """Create the 17 pre-existing PostgreSQL-migrated tables on SQLite and stamp ce1c86df94c5."""
    db_url = f"sqlite:///{db_path.as_posix()}"
    engine = _build_sqlite_engine(db_path)
    workspace_table_names = {
        "workspaces",
        "workspace_preferences",
        "budget_plans",
        "planned_expenses",
        "care_plans",
    }
    preexisting_tables = [
        table
        for name, table in Base.metadata.tables.items()
        if name not in workspace_table_names
    ]
    Base.metadata.create_all(bind=engine, tables=preexisting_tables)
    engine.dispose()

    cfg = _make_alembic_config(db_url)
    command.stamp(cfg, "ce1c86df94c5")
    return cfg


@pytest.fixture()
def isolated_env(tmp_path: Path) -> Generator[tuple[TestClient, sessionmaker[Session], Path], None, None]:
    """Spin up an isolated temp SQLite DB upgraded via Alembic d4f8a21b9c0e + fresh FastAPI app."""
    db_path = tmp_path / "arogyaone_test.sqlite3"
    db_url = f"sqlite:///{db_path.as_posix()}"

    alembic_cfg = _bootstrap_sqlite_at_previous_head(db_path)
    command.upgrade(alembic_cfg, "head")

    engine = _build_sqlite_engine(db_path)
    testing_session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with testing_session_local() as seed_session:
        _seed_minimal_geography(seed_session)

    test_settings = Settings(
        environment="test",
        database_url=db_url,
        assistant_enabled=False,
        rate_limit_enabled=True,
        rate_limit_default_per_window=200,
        rate_limit_compute_per_window=100,
        rate_limit_assistant_per_window=20,
    )
    app = create_app(settings_override=test_settings)

    def _override_get_db() -> Generator[Session, None, None]:
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as client:
        yield client, testing_session_local, db_path

    app.dependency_overrides.clear()
    engine.dispose()


def _create_workspace(client: TestClient) -> dict[str, str]:
    resp = client.post("/api/v1/workspaces")
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_alembic_sqlite_roundtrip_and_postgres_rls_sql(tmp_path: Path) -> None:
    """Verify migration d4f8a21b9c0e upgrades/downgrades cleanly on SQLite and emits Postgres RLS SQL."""
    db_path = tmp_path / "roundtrip.sqlite3"
    cfg = _bootstrap_sqlite_at_previous_head(db_path)

    command.upgrade(cfg, "head")
    command.downgrade(cfg, "ce1c86df94c5")
    command.upgrade(cfg, "head")

    sql_buf = io.StringIO()
    pg_cfg = _make_alembic_config("postgresql://user:pass@localhost:5432/db", stdout=sql_buf)
    with redirect_stdout(sql_buf):
        command.upgrade(pg_cfg, "ce1c86df94c5:d4f8a21b9c0e", sql=True)
    emitted_sql = sql_buf.getvalue()

    for table in ("workspaces", "workspace_preferences", "budget_plans", "planned_expenses"):
        assert f"CREATE TABLE {table}" in emitted_sql
        assert f'ALTER TABLE public."{table}" ENABLE ROW LEVEL SECURITY' in emitted_sql


def test_sqlite_database_url_rejected_in_production() -> None:
    """Ensure SQLite URLs are strictly blocked when environment is production."""
    settings = Settings(
        environment="production",
        database_url="sqlite:///local.db",
    )
    with pytest.raises(ValueError):
        settings.get_sqlalchemy_database_url()


def test_workspace_token_hashing_auth_expiry_revocation_and_log_redaction(
    isolated_env: tuple[TestClient, sessionmaker[Session], Path],
) -> None:
    """Verify CSPRNG token hashing, 401 guards, revocation, expiry, and log redaction."""
    client, session_factory, _ = isolated_env

    # Missing token
    res_missing = client.get("/api/v1/workspaces/current")
    assert res_missing.status_code == 401
    assert res_missing.json()["error"]["code"] == "WORKSPACE_TOKEN_REQUIRED"

    # Malformed token
    res_invalid = client.get(
        "/api/v1/workspaces/current",
        headers={"X-Workspace-Token": "not-a-valid-token"},
    )
    assert res_invalid.status_code == 401
    assert res_invalid.json()["error"]["code"] == "INVALID_WORKSPACE_TOKEN"

    # Create workspace
    created = _create_workspace(client)
    raw_token = created["workspace_token"]
    workspace_id = created["workspace_id"]
    assert raw_token.startswith("awt_")

    # Verify DB stores SHA-256 hash only, never raw token
    with session_factory() as db:
        ws = db.execute(select(Workspace).where(Workspace.workspace_id == workspace_id)).scalar_one()
        assert ws.token_hash == hash_workspace_token(raw_token)
        assert ws.token_hash != raw_token
        assert raw_token not in ws.token_hash

    # Verify /current never echoes raw token
    res_current = client.get(
        "/api/v1/workspaces/current",
        headers={"X-Workspace-Token": raw_token},
    )
    assert res_current.status_code == 200
    assert res_current.json()["workspace_id"] == workspace_id
    assert raw_token not in res_current.text

    # Verify log formatter redacts raw workspace tokens
    formatter = StructuredJsonFormatter()
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg=f"header value {raw_token} seen",
        args=(),
        exc_info=None,
    )
    formatted = formatter.format(record)
    assert raw_token not in formatted
    assert "[REDACTED_WORKSPACE_TOKEN]" in formatted

    # Revocation invalidates token
    res_revoke = client.post(
        "/api/v1/workspaces/current/revoke",
        headers={"X-Workspace-Token": raw_token},
    )
    assert res_revoke.status_code == 200
    assert res_revoke.json()["workspace_status"] == "revoked"

    res_after_revoke = client.get(
        "/api/v1/workspaces/current",
        headers={"X-Workspace-Token": raw_token},
    )
    assert res_after_revoke.status_code == 401
    assert res_after_revoke.json()["error"]["code"] == "WORKSPACE_REVOKED"

    # Expiry invalidates token
    second = _create_workspace(client)
    with session_factory() as db:
        ws2 = db.execute(
            select(Workspace).where(Workspace.workspace_id == second["workspace_id"])
        ).scalar_one()
        ws2.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

    res_expired = client.get(
        "/api/v1/workspaces/current",
        headers={"X-Workspace-Token": second["workspace_token"]},
    )
    assert res_expired.status_code == 401
    assert res_expired.json()["error"]["code"] == "WORKSPACE_EXPIRED"


def test_preferences_validation_and_persistence_across_restart(
    isolated_env: tuple[TestClient, sessionmaker[Session], Path],
) -> None:
    """Verify unconfigured empty state, DB geography validation, and fresh-engine persistence."""
    client, _session_factory, db_path = isolated_env
    ws = _create_workspace(client)
    headers = {"X-Workspace-Token": ws["workspace_token"]}

    # Empty state returns no invented defaults
    empty = client.get("/api/v1/preferences", headers=headers)
    assert empty.status_code == 200
    body = empty.json()
    assert body["configured"] is False
    assert body["state"] is None
    assert body["district"] is None
    assert body["budget_preference_label"] is None
    assert body["budget_min"] is None
    assert body["budget_max"] is None
    assert body["priorities"] == []

    # Invalid state/district rejected
    assert (
        client.put(
            "/api/v1/preferences",
            headers=headers,
            json={"state": "Atlantis"},
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/api/v1/preferences",
            headers=headers,
            json={"state": "Madhya Pradesh", "district": "NonExistentCity"},
        ).status_code
        == 422
    )

    # Invalid budget label / priority / reversed range rejected
    assert (
        client.put(
            "/api/v1/preferences",
            headers=headers,
            json={"budget_preference_label": "Free forever"},
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/api/v1/preferences",
            headers=headers,
            json={"priorities": ["made_up_priority"]},
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/api/v1/preferences",
            headers=headers,
            json={"budget_min": 5000, "budget_max": 1000},
        ).status_code
        == 422
    )

    # Valid save derives exact range from controlled label
    saved = client.put(
        "/api/v1/preferences",
        headers=headers,
        json={
            "state": "madhya pradesh",
            "district": "bhopal",
            "budget_preference_label": "₹3,000 – ₹5,000",
            "budget_applies_to": "One service",
            "priorities": ["cost", "clarity", "cost"],
        },
    )
    assert saved.status_code == 200, saved.text
    sbody = saved.json()
    assert sbody["configured"] is True
    assert sbody["state"] == "Madhya Pradesh"
    assert sbody["district"] == "Bhopal"
    assert sbody["budget_min"] == 3000.0
    assert sbody["budget_max"] == 5000.0
    assert sbody["budget_currency"] == "INR"
    assert sbody["priorities"] == ["cost", "clarity"]

    # Open-ended label derives null upper bound (never hardcoded 30000)
    open_ended = client.put(
        "/api/v1/preferences",
        headers=headers,
        json={
            "state": "Madhya Pradesh",
            "district": "Indore",
            "budget_preference_label": "Above ₹25,000",
            "budget_applies_to": "Overall care",
            "priorities": ["public"],
        },
    )
    assert open_ended.status_code == 200
    assert open_ended.json()["budget_min"] == 25000.0
    assert open_ended.json()["budget_max"] is None
    assert open_ended.json()["budget_currency"] == "INR"

    # Simulate backend restart using a brand new SQLAlchemy engine
    fresh_engine = _build_sqlite_engine(db_path)
    fresh_session_cls = sessionmaker(bind=fresh_engine)
    try:
        with fresh_session_cls() as fresh_db:
            persisted = fresh_db.execute(
                select(WorkspacePreference).where(
                    WorkspacePreference.workspace_id == ws["workspace_id"]
                )
            ).scalar_one()
            assert persisted.district == "Indore"
            assert persisted.budget_preference_label == "Above ₹25,000"
            assert persisted.budget_max is None
    finally:
        fresh_engine.dispose()


def test_budget_calculation_decimal_accuracy_overrun_override_and_expense_crud(
    isolated_env: tuple[TestClient, sessionmaker[Session], Path],
) -> None:
    """Verify full budget lifecycle: unconfigured, derived, override, CRUD, overrun, mixed currency."""
    client, _session_factory, _db_path = isolated_env
    ws = _create_workspace(client)
    headers = {"X-Workspace-Token": ws["workspace_token"]}

    # Unconfigured budget has no invented limit
    b0 = client.get("/api/v1/budget", headers=headers)
    assert b0.status_code == 200
    assert b0.json()["budget_limit"] is None
    assert b0.json()["budget_source"] == "not_configured"
    assert b0.json()["allocated_amount"] == 0.0
    assert b0.json()["remaining_amount"] is None

    # Save preference with ₹3,000 – ₹5,000
    client.put(
        "/api/v1/preferences",
        headers=headers,
        json={
            "state": "Madhya Pradesh",
            "district": "Bhopal",
            "budget_preference_label": "₹3,000 – ₹5,000",
            "budget_applies_to": "Overall care",
            "priorities": ["cost"],
        },
    )
    b1 = client.get("/api/v1/budget", headers=headers).json()
    assert b1["budget_limit"] == 5000.0
    assert b1["budget_currency"] == "INR"
    assert b1["budget_source"] == "preference_range_upper"

    # Invalid expense payloads rejected
    assert (
        client.post(
            "/api/v1/budget/expenses",
            headers=headers,
            json={"description": "   ", "amount": 100, "category": "Travel"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/budget/expenses",
            headers=headers,
            json={"description": "Zero", "amount": 0, "category": "Travel"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/budget/expenses",
            headers=headers,
            json={"description": "Negative", "amount": -50, "category": "Travel"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/budget/expenses",
            headers=headers,
            json={"description": "Bad cat", "amount": 50, "category": "Entertainment"},
        ).status_code
        == 422
    )

    # Decimal accuracy (0.1 + 0.2 == 0.3, never 0.30000000000000004)
    e1 = client.post(
        "/api/v1/budget/expenses",
        headers=headers,
        json={"description": "  Clinic   visit  ", "amount": 2000.1, "category": "Consultation"},
    )
    assert e1.status_code == 201, e1.text
    assert e1.json()["description"] == "Clinic visit"
    e1_id = e1.json()["expense_id"]

    e2 = client.post(
        "/api/v1/budget/expenses",
        headers=headers,
        json={"description": "Lab panel", "amount": 1000.2, "category": "Diagnostic test"},
    )
    assert e2.status_code == 201
    e2_id = e2.json()["expense_id"]

    b2 = client.get("/api/v1/budget", headers=headers).json()
    assert b2["allocated_amount"] == 3000.3
    assert b2["remaining_amount"] == 1999.7
    assert b2["is_over_budget"] is False
    assert b2["over_budget_amount"] == 0.0
    assert b2["expenses_count"] == 2

    # Empty PATCH rejected
    assert client.patch(f"/api/v1/budget/expenses/{e1_id}", headers=headers, json={}).status_code == 422

    # Edit triggers budget overrun — remaining must stay negative (never clamped to 0)
    patched = client.patch(
        f"/api/v1/budget/expenses/{e1_id}",
        headers=headers,
        json={"amount": 4500.0, "description": "Specialist visit"},
    )
    assert patched.status_code == 200
    assert patched.json()["amount"] == 4500.0
    assert patched.json()["description"] == "Specialist visit"

    b3 = client.get("/api/v1/budget", headers=headers).json()
    assert b3["allocated_amount"] == 5500.2
    assert b3["remaining_amount"] == -500.2
    assert b3["is_over_budget"] is True
    assert b3["over_budget_amount"] == 500.2
    assert b3["utilization_pct"] == 110.0

    # Custom budget override and clearing back to preference
    b_override = client.put(
        "/api/v1/budget",
        headers=headers,
        json={"budget_limit": 8000, "currency": "INR", "budget_context": "Overall care"},
    )
    assert b_override.status_code == 200
    assert b_override.json()["budget_source"] == "custom_budget_plan"
    assert b_override.json()["budget_limit"] == 8000.0
    assert b_override.json()["remaining_amount"] == 2499.8
    assert b_override.json()["is_over_budget"] is False

    b_cleared = client.put(
        "/api/v1/budget",
        headers=headers,
        json={"budget_limit": None, "currency": "INR"},
    )
    assert b_cleared.status_code == 200
    assert b_cleared.json()["budget_source"] == "preference_range_upper"
    assert b_cleared.json()["budget_limit"] == 5000.0

    # Mixed currency prevents unsafe scalar summation
    e_usd = client.post(
        "/api/v1/budget/expenses",
        headers=headers,
        json={"description": "External consult", "amount": 25.0, "currency": "USD", "category": "Other"},
    )
    assert e_usd.status_code == 201
    b_mixed = client.get("/api/v1/budget", headers=headers).json()
    assert b_mixed["currency_status"] == "mixed_currencies"
    assert b_mixed["allocated_amount"] is None
    assert b_mixed["remaining_amount"] is None
    assert b_mixed["allocated_totals_by_currency"] == {"INR": 5500.2, "USD": 25.0}

    # Delete USD expense and verify list/summary recover cleanly
    d_usd = client.delete(f"/api/v1/budget/expenses/{e_usd.json()['expense_id']}", headers=headers)
    assert d_usd.status_code == 200
    assert d_usd.json() == {"deleted": True, "expense_id": e_usd.json()["expense_id"]}

    exp_list = client.get("/api/v1/budget/expenses", headers=headers).json()
    assert exp_list["total_count"] == 2
    assert exp_list["currency_status"] == "single_currency"
    assert exp_list["allocated_amount"] == 5500.2

    # Delete remaining
    assert client.delete(f"/api/v1/budget/expenses/{e1_id}", headers=headers).status_code == 200
    assert client.delete(f"/api/v1/budget/expenses/{e2_id}", headers=headers).status_code == 200
    b_empty = client.get("/api/v1/budget", headers=headers).json()
    assert b_empty["expenses_count"] == 0
    assert b_empty["allocated_amount"] == 0.0
    assert b_empty["remaining_amount"] == 5000.0

    # Not sure yet preference yields null limit (no fake 30000)
    client.put(
        "/api/v1/preferences",
        headers=headers,
        json={"budget_preference_label": "Not sure yet", "priorities": []},
    )
    b_unsure = client.get("/api/v1/budget", headers=headers).json()
    assert b_unsure["budget_limit"] is None
    assert b_unsure["budget_source"] == "not_configured"


def test_cross_workspace_isolation_and_cascade_delete(
    isolated_env: tuple[TestClient, sessionmaker[Session], Path],
) -> None:
    """Verify workspaces cannot access or mutate each other's preferences, budgets, or expenses."""
    client, session_factory, _ = isolated_env
    ws_a = _create_workspace(client)
    ws_b = _create_workspace(client)
    headers_a = {"X-Workspace-Token": ws_a["workspace_token"]}
    headers_b = {"X-Workspace-Token": ws_b["workspace_token"]}

    client.put(
        "/api/v1/preferences",
        headers=headers_a,
        json={"state": "Madhya Pradesh", "district": "Bhopal", "budget_preference_label": "₹1,000 – ₹3,000"},
    )
    client.put("/api/v1/budget", headers=headers_a, json={"budget_limit": 2500, "currency": "INR"})
    exp_a = client.post(
        "/api/v1/budget/expenses",
        headers=headers_a,
        json={"description": "Private A expense", "amount": 500, "category": "Travel"},
    ).json()

    # Workspace B sees empty isolated state
    assert client.get("/api/v1/preferences", headers=headers_b).json()["configured"] is False
    assert client.get("/api/v1/budget", headers=headers_b).json()["expenses_count"] == 0
    assert client.get("/api/v1/budget/expenses", headers=headers_b).json()["total_count"] == 0

    # Workspace B cannot edit or delete Workspace A's expense
    assert (
        client.patch(
            f"/api/v1/budget/expenses/{exp_a['expense_id']}",
            headers=headers_b,
            json={"amount": 999},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/budget/expenses/{exp_a['expense_id']}",
            headers=headers_b,
        ).status_code
        == 404
    )

    # Deleting Workspace A cascades cleanly to its child records
    with session_factory() as db:
        obj = db.execute(
            select(Workspace).where(Workspace.workspace_id == ws_a["workspace_id"])
        ).scalar_one()
        db.delete(obj)
        db.commit()
        assert (
            db.execute(
                select(WorkspacePreference).where(WorkspacePreference.workspace_id == ws_a["workspace_id"])
            ).scalar_one_or_none()
            is None
        )
        assert (
            db.execute(
                select(BudgetPlan).where(BudgetPlan.workspace_id == ws_a["workspace_id"])
            ).scalar_one_or_none()
            is None
        )
        assert (
            db.execute(
                select(PlannedExpense).where(PlannedExpense.workspace_id == ws_a["workspace_id"])
            ).scalar_one_or_none()
            is None
        )
