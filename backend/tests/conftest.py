"""Shared pytest fixtures ensuring clean in-memory rate-limit state across tests."""

from collections.abc import Generator

import pytest

from app.main import app


@pytest.fixture(autouse=True)
def reset_global_app_rate_limiter() -> Generator[None, None, None]:
    """Reset the shared module-level app limiter before and after each test."""
    limiter = getattr(app.state, "rate_limiter", None)
    if limiter is not None:
        limiter.reset()
    yield
    if limiter is not None:
        limiter.reset()
