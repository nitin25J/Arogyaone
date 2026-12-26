"""Diagnostic guideline and critical limit provider abstractions."""

from __future__ import annotations

import abc

from pydantic import BaseModel

from app.providers.clinical.base import ClinicalDataProvider, ProviderResult


class DiagnosticThresholdRecord(BaseModel):
    """Externally retrieved clinical diagnostic threshold."""

    metric_id: str
    condition_name: str
    cutoff_value: float
    comparison_operator: str
    unit: str
    source_guideline: str


class CriticalLimitRecord(BaseModel):
    """Externally retrieved critical/panic laboratory limit."""

    metric_id: str
    critical_low: float | None = None
    critical_high: float | None = None
    unit: str
    limit_type: str
    clinical_urgency: str


class DiagnosticGuidelineProvider(ClinicalDataProvider, abc.ABC):
    """Abstract provider for licensed clinical diagnostic guidelines."""

    @abc.abstractmethod
    async def get_diagnostic_thresholds(
        self,
        metric_id: str,
    ) -> ProviderResult[list[DiagnosticThresholdRecord]]:
        """Fetch guideline thresholds for a canonical biomarker."""


class CriticalLimitProvider(ClinicalDataProvider, abc.ABC):
    """Abstract provider for critical/panic laboratory limits."""

    @abc.abstractmethod
    async def get_critical_limits(
        self,
        metric_id: str,
    ) -> ProviderResult[list[CriticalLimitRecord]]:
        """Fetch critical/panic limits for a canonical biomarker."""
