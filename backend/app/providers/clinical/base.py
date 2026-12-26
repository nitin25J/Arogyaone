"""Base abstractions and typed errors for external clinical data providers."""

from __future__ import annotations

import abc
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

from app.providers.clinical.source_metadata import DataValidationStatus, SourceProvenance


T = TypeVar("T")


class ProviderError(Exception):
    """Base error raised by external clinical data providers."""

    def __init__(self, provider_name: str, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.provider_name = provider_name
        self.message = message
        self.status_code = status_code


class ProviderTimeoutError(ProviderError):
    """Raised when an external clinical data provider times out."""


class ProviderAuthError(ProviderError):
    """Raised when external provider authentication fails (401/403)."""


class ProviderRateLimitError(ProviderError):
    """Raised when an external provider enforces rate limiting (429)."""


class ProviderUnavailableError(ProviderError):
    """Raised when a required external provider is unconfigured or unreachable."""


class ProviderResponseValidationError(ProviderError):
    """Raised when an external provider returns malformed or schema-invalid data."""


class ProviderResult(BaseModel, Generic[T]):
    """Envelope returned by external clinical data providers with provenance."""

    data: T | None = None
    provenance: list[SourceProvenance] = Field(default_factory=list)
    validation_status: DataValidationStatus = DataValidationStatus.UNAVAILABLE
    reason: str | None = None


class ClinicalDataProvider(abc.ABC):
    """Abstract base class for all external clinical reference providers."""

    @property
    @abc.abstractmethod
    def provider_name(self) -> str:
        """Human-readable identifier of the external provider."""

    @property
    @abc.abstractmethod
    def is_configured(self) -> bool:
        """Whether required URL/credentials are configured for live requests."""

    @abc.abstractmethod
    async def check_availability(self) -> bool:
        """Check whether the provider is configured and reachable."""
