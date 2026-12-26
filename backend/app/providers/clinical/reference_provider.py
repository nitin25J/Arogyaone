"""Reference interval provider abstraction."""

from __future__ import annotations

import abc

from pydantic import BaseModel

from app.providers.clinical.base import (
    ClinicalDataProvider,
    ProviderResult,
    ProviderUnavailableError,
)
from app.providers.clinical.source_metadata import DataValidationStatus


class ReferenceIntervalRecord(BaseModel):
    """Externally retrieved biological reference interval."""

    metric_id: str
    unit: str
    min_normal: float
    max_normal: float
    population: str
    gender: str
    age_min_years: float
    age_max_years: float
    pregnancy_status: str
    analytical_method: str | None = None


class ReferenceIntervalProvider(ClinicalDataProvider, abc.ABC):
    """Abstract provider for dynamic clinical reference intervals."""

    @abc.abstractmethod
    async def get_reference_intervals(
        self,
        metric_id: str,
        *,
        biological_sex: str | None = None,
        age_years: float | None = None,
        is_pregnant: bool | None = None,
    ) -> ProviderResult[list[ReferenceIntervalRecord]]:
        """Fetch context-matched reference intervals without sending PII."""


class UnconfiguredReferenceIntervalProvider(ReferenceIntervalProvider):
    """
    Explicitly reports UNAVAILABLE when no licensed external reference-interval
    provider is configured (never invents endpoints or silently falls back).
    """

    @property
    def provider_name(self) -> str:
        return "Unconfigured Reference Interval Provider"

    @property
    def is_configured(self) -> bool:
        return False

    async def check_availability(self) -> bool:
        return False

    async def get_reference_intervals(
        self,
        metric_id: str,
        *,
        biological_sex: str | None = None,
        age_years: float | None = None,
        is_pregnant: bool | None = None,
    ) -> ProviderResult[list[ReferenceIntervalRecord]]:
        raise ProviderUnavailableError(
            self.provider_name,
            "No licensed external clinical reference-interval provider is configured.",
        )
