"""SQLAlchemy engine, session factory, and connectivity health check."""

from functools import lru_cache
import logging

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings


logger = logging.getLogger("arogyaone.db")


def create_db_engine(settings: Settings) -> Engine:
    """Create a synchronous SQLAlchemy 2.0 engine (psycopg v3 for PG, pysqlite for local dev)."""
    database_url = settings.get_sqlalchemy_database_url()
    if database_url.startswith("sqlite"):
        engine = create_engine(
            database_url,
            connect_args={"check_same_thread": False},
            pool_pre_ping=True,
            echo=False,
        )

        @event.listens_for(engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:  # type: ignore[no-untyped-def]
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine

    return create_engine(
        database_url,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout,
        pool_recycle=settings.db_pool_recycle,
        pool_pre_ping=True,
        connect_args={
            "sslmode": settings.db_ssl_mode,
            "connect_timeout": settings.db_connect_timeout,
        },
        echo=False,
    )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the cached SQLAlchemy Engine configured from application settings."""
    return create_db_engine(get_settings())


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    """Return the cached SQLAlchemy Session factory."""
    return sessionmaker(
        bind=get_engine(),
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        class_=Session,
    )


def dispose_engine() -> None:
    """Dispose the active SQLAlchemy engine pool and clear cached factories."""
    if get_engine.cache_info().currsize > 0:
        get_engine().dispose()
    get_session_factory.cache_clear()
    get_engine.cache_clear()


def check_database_connectivity() -> bool:
    """Execute SELECT 1 to verify database connectivity without exposing secrets."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1")).scalar()
        return result == 1
    except (SQLAlchemyError, RuntimeError, ValueError) as exc:
        logger.error("Database connectivity check failed: %s", type(exc).__name__)
        return False
