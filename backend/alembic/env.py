"""Alembic migration environment configured securely via pydantic-settings."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import get_settings
from app.db.base import Base
import app.models  # noqa: F401  -- registers all 10 ORM models on Base.metadata


config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _get_database_url() -> str:
    """Use an explicit Alembic override if provided; otherwise load from Settings."""
    configured = config.get_main_option("sqlalchemy.url")
    if configured and configured.strip():
        return configured.strip()
    return get_settings().get_sqlalchemy_database_url()


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode without opening a database connection."""
    url = _get_database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode using a short-lived NullPool engine."""
    settings = get_settings()
    url = _get_database_url()
    is_sqlite = url.startswith("sqlite")
    connect_args: dict[str, object] = (
        {"check_same_thread": False}
        if is_sqlite
        else {
            "sslmode": settings.db_ssl_mode,
            "connect_timeout": settings.db_connect_timeout,
        }
    )
    connectable = create_engine(
        url,
        poolclass=pool.NullPool,
        connect_args=connect_args,
        echo=False,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
            render_as_batch=is_sqlite,
        )

        with context.begin_transaction():
            context.run_migrations()

    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
