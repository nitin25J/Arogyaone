"""Unit metadata provider abstraction."""

from __future__ import annotations

import abc

from pydantic import BaseModel

from app.providers.clinical.base import ClinicalDataProvider, ProviderResult


class UnitMetadataRecord(BaseModel):
    """Externally retrieved unit conversion metadata."""

    metric_id: str
    alternative_unit: str
    standard_unit: str
    conversion_type: str
    conversion_factor: float | None = None
    handler_name: str


class UnitMetadataProvider(ClinicalDataProvider, abc.ABC):
    """Abstract provider for dynamic unit conversion metadata."""

    @abc.abstractmethod
    async def get_unit_conversions(
        self,
        metric_id: str,
    ) -> ProviderResult[list[UnitMetadataRecord]]:
        """Fetch supported unit conversions for a canonical biomarker."""
