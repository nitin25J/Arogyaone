"""Isolated automated tests for workspace-scoped personal care plans."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import redirect_stdout
import io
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
from app.db.base import Base
from app.db.dependencies import get_db
from app.db.session import create_db_engine
from app.main import create_app
from app.models import CarePlan, Workspace


BACKEND_DIR = Path(__file__).resolve().parents[1]


def _make_alembic_config(db_url: str, stdout: io.StringIO | None = None) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"), stdout=stdout)
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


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


def _bootstrap_sqlite_at_d4f8(db_path: Path) -> Config:
    """Create all 21 pre-existing tables on SQLite and stamp d4f8a21b9c0e."""
    db_url = f"sqlite:///{db_path.as_posix()}"
    engine = _build_sqlite_engine(db_path)
    preexisting = [
        table for name, table in Base.metadata.tables.items() if name != "care_plans"
    ]
    Base.metadata.create_all(bind=engine, tables=preexisting)
    engine.dispose()

    cfg = _make_alembic_config(db_url)
    command.stamp(cfg, "d4f8a21b9c0e")
    return cfg


@pytest.fixture()
def isolated_env(tmp_path: Path) -> Generator[tuple[TestClient, sessionmaker[Session], Path], None, None]:
    """Spin up an isolated temp SQLite DB upgraded via Alembic e7b3c91a4d2f."""
    db_path = tmp_path / "arogyaone_care_plans_test.sqlite3"
    db_url = f"sqlite:///{db_path.as_posix()}"

    cfg = _bootstrap_sqlite_at_d4f8(db_path)
    command.upgrade(cfg, "head")

    engine = _build_sqlite_engine(db_path)
    session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    test_settings = Settings(
        environment="test",
        database_url=db_url,
        assistant_enabled=False,
        rate_limit_enabled=True,
        rate_limit_default_per_window=200,
        rate_limit_compute_per_window=100,
    )
    app = create_app(settings_override=test_settings)

    def _override_get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as client:
        yield client, session_factory, db_path

    app.dependency_overrides.clear()
    engine.dispose()


def _create_workspace(client: TestClient) -> dict[str, str]:
    resp = client.post("/api/v1/workspaces")
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_care_plans_alembic_roundtrip_and_postgres_rls_sql(tmp_path: Path) -> None:
    """Verify migration e7b3c91a4d2f upgrades/downgrades on SQLite and emits Postgres RLS."""
    db_path = tmp_path / "cp_roundtrip.sqlite3"
    cfg = _bootstrap_sqlite_at_d4f8(db_path)

    command.upgrade(cfg, "head")
    command.downgrade(cfg, "d4f8a21b9c0e")
    command.upgrade(cfg, "head")

    sql_buf = io.StringIO()
    pg_cfg = _make_alembic_config("postgresql://user:pass@localhost:5432/db", stdout=sql_buf)
    with redirect_stdout(pg_cfg.stdout):
        command.upgrade(pg_cfg, "d4f8a21b9c0e:e7b3c91a4d2f", sql=True)
    emitted_sql = sql_buf.getvalue()

    assert "CREATE TABLE care_plans" in emitted_sql
    assert 'ALTER TABLE public."care_plans" ENABLE ROW LEVEL SECURITY' in emitted_sql


def test_care_plans_crud_validation_duplicates_and_restart_persistence(
    isolated_env: tuple[TestClient, sessionmaker[Session], Path],
) -> None:
    """Verify empty state, create, duplicate 409, detail, edit, toggle, delete, and restart."""
    client, _session_factory, db_path = isolated_env
    ws = _create_workspace(client)
    headers = {"X-Workspace-Token": ws["workspace_token"]}

    # Empty state returns no fabricated plans and includes non-clinical disclaimer
    empty = client.get("/api/v1/care-plans", headers=headers)
    assert empty.status_code == 200
    ebody = empty.json()
    assert ebody["items"] == []
    assert ebody["total_count"] == 0
    assert ebody["completed_count"] == 0
    assert ebody["in_progress_count"] == 0
    assert "not clinical diagnoses" in ebody["disclaimer"].lower()

    # Validation errors on blank/overlong/extra fields
    assert client.post("/api/v1/care-plans", headers=headers, json={"plan_name": "   "}).status_code == 422
    assert (
        client.post("/api/v1/care-plans", headers=headers, json={"plan_name": "x" * 201}).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/care-plans",
            headers=headers,
            json={"plan_name": "Valid", "workspace_id": "ws_spoofed"},
        ).status_code
        == 422
    )

    # Create plan (collapses extra whitespace)
    created = client.post(
        "/api/v1/care-plans",
        headers=headers,
        json={"plan_name": "  Diagnostic   Follow-up  "},
    )
    assert created.status_code == 201, created.text
    cbody = created.json()
    assert cbody["plan_name"] == "Diagnostic Follow-up"
    assert cbody["status"] == "in_progress"
    plan_id = cbody["plan_id"]

    # Case-insensitive duplicate blocked (prevents repeated submission duplicates)
    dup = client.post(
        "/api/v1/care-plans",
        headers=headers,
        json={"plan_name": "diagnostic follow-up"},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "DUPLICATE_CARE_PLAN"

    # Detail lookup
    detail = client.get(f"/api/v1/care-plans/{plan_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["plan_id"] == plan_id

    # Empty patch rejected
    assert client.patch(f"/api/v1/care-plans/{plan_id}", headers=headers, json={}).status_code == 422

    # Invalid status rejected
    assert (
        client.patch(f"/api/v1/care-plans/{plan_id}", headers=headers, json={"status": "archived"}).status_code
        == 422
    )

    # Toggle complete & rename
    completed = client.patch(
        f"/api/v1/care-plans/{plan_id}",
        headers=headers,
        json={"status": "completed"},
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"

    renamed = client.patch(
        f"/api/v1/care-plans/{plan_id}",
        headers=headers,
        json={"plan_name": "Updated Lab Follow-up"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["plan_name"] == "Updated Lab Follow-up"
    assert renamed.json()["status"] == "completed"

    # Simulate backend restart with fresh engine
    fresh_engine = _build_sqlite_engine(db_path)
    fresh_session = sessionmaker(bind=fresh_engine)
    try:
        with fresh_session() as db:
            persisted = db.execute(
                select(CarePlan).where(CarePlan.plan_id == plan_id)
            ).scalar_one()
            assert persisted.plan_name == "Updated Lab Follow-up"
            assert persisted.status == "completed"
    finally:
        fresh_engine.dispose()

    # Toggle back to in_progress
    reopened = client.patch(
        f"/api/v1/care-plans/{plan_id}",
        headers=headers,
        json={"status": "in_progress"},
    )
    assert reopened.status_code == 200
    assert reopened.json()["status"] == "in_progress"

    listed = client.get("/api/v1/care-plans", headers=headers).json()
    assert listed["total_count"] == 1
    assert listed["completed_count"] == 0
    assert listed["in_progress_count"] == 1

    # Delete plan
    deleted = client.delete(f"/api/v1/care-plans/{plan_id}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True, "plan_id": plan_id}
    assert client.get(f"/api/v1/care-plans/{plan_id}", headers=headers).status_code == 404
    assert client.get("/api/v1/care-plans", headers=headers).json()["total_count"] == 0


def test_care_plans_workspace_isolation_auth_and_cascade(
    isolated_env: tuple[TestClient, sessionmaker[Session], Path],
) -> None:
    """Verify strict workspace scoping, 401 guards, same name allowed across workspaces, and cascade."""
    client, session_factory, _db_path = isolated_env

    # Auth guards
    assert client.get("/api/v1/care-plans").status_code == 401
    assert (
        client.get("/api/v1/care-plans", headers={"X-Workspace-Token": "invalid"}).status_code
        == 401
    )

    ws_a = _create_workspace(client)
    ws_b = _create_workspace(client)
    headers_a = {"X-Workspace-Token": ws_a["workspace_token"]}
    headers_b = {"X-Workspace-Token": ws_b["workspace_token"]}

    plan_a = client.post(
        "/api/v1/care-plans",
        headers=headers_a,
        json={"plan_name": "Diagnostic Follow-up"},
    ).json()

    # Different workspace can create same plan name independently
    plan_b = client.post(
        "/api/v1/care-plans",
        headers=headers_b,
        json={"plan_name": "Diagnostic Follow-up"},
    )
    assert plan_b.status_code == 201
    assert plan_b.json()["plan_id"] != plan_a["plan_id"]

    # Workspace B cannot read, edit, or delete Workspace A's plan
    b_list = client.get("/api/v1/care-plans", headers=headers_b).json()
    assert [p["plan_id"] for p in b_list["items"]] == [plan_b.json()["plan_id"]]
    assert client.get(f"/api/v1/care-plans/{plan_a['plan_id']}", headers=headers_b).status_code == 404
    assert (
        client.patch(
            f"/api/v1/care-plans/{plan_a['plan_id']}",
            headers=headers_b,
            json={"status": "completed"},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/care-plans/{plan_a['plan_id']}",
            headers=headers_b,
        ).status_code
        == 404
    )

    # Revoking Workspace A blocks access
    assert client.post("/api/v1/workspaces/current/revoke", headers=headers_a).status_code == 200
    assert client.get("/api/v1/care-plans", headers=headers_a).status_code == 401

    # Deleting Workspace A cascades cleanly to its care plans
    with session_factory() as db:
        obj = db.execute(
            select(Workspace).where(Workspace.workspace_id == ws_a["workspace_id"])
        ).scalar_one()
        db.delete(obj)
        db.commit()
        assert (
            db.execute(select(CarePlan).where(CarePlan.plan_id == plan_a["plan_id"])).scalar_one_or_none()
            is None
        )
        # Workspace B's plan remains intact
        assert (
            db.execute(select(CarePlan).where(CarePlan.plan_id == plan_b.json()["plan_id"])).scalar_one_or_none()
            is not None
        )
