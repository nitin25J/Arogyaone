"""Unit tests for database URL normalization, session lifecycle, and error handling."""

from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.db.dependencies import get_db
from app.db.session import check_database_connectivity


def test_database_url_normalizes_to_psycopg_with_sslmode() -> None:
    """Verify postgres:// and postgresql:// URLs normalize to postgresql+psycopg with sslmode."""
    settings = Settings(
        _env_file=None,
        database_url="postgresql://user:dummy_secret@localhost:5432/postgres",
    )
    normalized = settings.get_sqlalchemy_database_url()
    assert normalized.startswith("postgresql+psycopg://")
    assert "sslmode=require" in normalized
    assert "dummy_secret" not in repr(settings)
    assert "dummy_secret" not in str(settings)


def test_database_url_missing_raises_sanitized_runtime_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify missing DATABASE_URL fails cleanly without leaking internals."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    settings = Settings(_env_file=None, database_url=None)
    with pytest.raises(RuntimeError, match="DATABASE_URL is not configured"):
        settings.get_sqlalchemy_database_url()


def test_get_db_closes_session_on_success(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify get_db yields a session and always closes it after request completion."""
    fake_session = MagicMock()
    monkeypatch.setattr(
        "app.db.dependencies.get_session_factory",
        lambda: MagicMock(return_value=fake_session),
    )

    gen = get_db()
    yielded = next(gen)
    assert yielded is fake_session

    with pytest.raises(StopIteration):
        next(gen)

    fake_session.rollback.assert_not_called()
    fake_session.close.assert_called_once()


def test_get_db_rolls_back_and_closes_on_exception(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify get_db rolls back uncommitted work and closes session on exception."""
    fake_session = MagicMock()
    monkeypatch.setattr(
        "app.db.dependencies.get_session_factory",
        lambda: MagicMock(return_value=fake_session),
    )

    gen = get_db()
    next(gen)
    with pytest.raises(ValueError):
        gen.throw(ValueError("simulated failure"))

    fake_session.rollback.assert_called_once()
    fake_session.close.assert_called_once()


def test_check_database_connectivity_handles_sqlalchemy_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify check_database_connectivity returns False cleanly when DB raises OperationalError."""
    fake_engine = MagicMock()
    fake_engine.connect.side_effect = OperationalError("SELECT 1", {}, Exception("down"))
    monkeypatch.setattr("app.db.session.get_engine", lambda: fake_engine)

    assert check_database_connectivity() is False


def test_check_database_connectivity_returns_true_on_select_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify check_database_connectivity executes SELECT 1 and returns True."""
    fake_conn = MagicMock()
    fake_conn.execute.return_value.scalar.return_value = 1
    fake_engine = MagicMock()
    fake_engine.connect.return_value.__enter__.return_value = fake_conn
    monkeypatch.setattr("app.db.session.get_engine", lambda: fake_engine)

    assert check_database_connectivity() is True


def test_centralized_search_and_dataset_config_defaults_and_overrides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify centralized search thresholds and dataset ZIP path support env overrides."""
    defaults = Settings(_env_file=None)
    assert defaults.search_min_fuzzy_query_length == 3
    assert defaults.search_similarity_threshold == 0.30
    assert defaults.search_word_similarity_threshold == 0.48
    assert defaults.suggestion_min_query_length == 2
    assert defaults.get_dataset_zip_path().name == "Arogyaone_Final_Dataset.zip"

    monkeypatch.setenv("SEARCH_MIN_FUZZY_QUERY_LENGTH", "5")
    monkeypatch.setenv("SEARCH_SIMILARITY_THRESHOLD", "0.42")
    monkeypatch.setenv("SEARCH_WORD_SIMILARITY_THRESHOLD", "0.55")
    monkeypatch.setenv("SUGGESTION_MIN_QUERY_LENGTH", "4")
    monkeypatch.setenv("DATASET_ZIP_PATH", "custom_archive.zip")

    overridden = Settings(_env_file=None)
    assert overridden.search_min_fuzzy_query_length == 5
    assert overridden.search_similarity_threshold == 0.42
    assert overridden.search_word_similarity_threshold == 0.55
    assert overridden.suggestion_min_query_length == 4
    assert overridden.get_dataset_zip_path().name == "custom_archive.zip"
