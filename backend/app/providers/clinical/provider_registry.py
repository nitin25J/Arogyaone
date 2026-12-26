"""Registry managing external clinical data providers and availability checks."""

from __future__ import annotations

from app.providers.clinical.biomarker_provider import BiomarkerProvider
from app.providers.clinical.reference_provider import (
    ReferenceIntervalProvider,
    UnconfiguredReferenceIntervalProvider,
)
from app.providers.clinical.threshold_provider import (
    CriticalLimitProvider,
    DiagnosticGuidelineProvider,
)
from app.providers.clinical.unit_provider import UnitMetadataProvider


class ClinicalProviderRegistry:
    """Central registry for external clinical data providers."""

    def __init__(
        self,
        *,
        biomarker_provider: BiomarkerProvider | None = None,
        reference_provider: ReferenceIntervalProvider | None = None,
        guideline_provider: DiagnosticGuidelineProvider | None = None,
        critical_limit_provider: CriticalLimitProvider | None = None,
        unit_provider: UnitMetadataProvider | None = None,
    ) -> None:
        self.biomarker_provider = biomarker_provider
        self.reference_provider = reference_provider or UnconfiguredReferenceIntervalProvider()
        self.guideline_provider = guideline_provider
        self.critical_limit_provider = critical_limit_provider
        self.unit_provider = unit_provider

    async def get_status_summary(self) -> dict[str, dict[str, object]]:
        """Report configuration and reachability status of registered providers."""
        providers = {
            "biomarker": self.biomarker_provider,
            "reference_interval": self.reference_provider,
            "diagnostic_guideline": self.guideline_provider,
            "critical_limit": self.critical_limit_provider,
            "unit_metadata": self.unit_provider,
        }
        summary: dict[str, dict[str, object]] = {}
        for key, provider in providers.items():
            if provider is None:
                summary[key] = {"configured": False, "available": False, "name": None}
            else:
                configured = provider.is_configured
                available = await provider.check_availability() if configured else False
                summary[key] = {
                    "configured": configured,
                    "available": available,
                    "name": provider.provider_name,
                }
        return summary
