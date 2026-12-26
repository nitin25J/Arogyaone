"""Tests for generic de-hardcoded parsing and dynamic clinical data providers."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.providers.clinical import (
    BiomarkerRecord,
    ClinicalProviderRegistry,
    DataValidationStatus,
    LoincFhirBiomarkerProvider,
    ProviderAuthError,
    ProviderRateLimitError,
    ProviderResponseValidationError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    SourceProvenance,
    UnconfiguredReferenceIntervalProvider,
    evaluate_freshness,
    resolve_multi_source_consensus,
)
from app.schemas.reports import PageExtractionResult
from app.services.report_parser import parse_observations


def test_generic_parser_extracts_arbitrary_unlisted_biomarker() -> None:
    """Parser must extract unknown tests without any hardcoded biomarker dictionary."""
    pages = [
        PageExtractionResult(
            page_number=1,
            extraction_method="embedded_text",
            text="Unrecognized Test Name: 45 mg/dL 10 - 50",
            char_count=41,
            average_confidence=1.0,
        )
    ]
    observations, _dates, _diags = parse_observations(pages)
    assert len(observations) == 1
    obs = observations[0]
    assert obs.raw_label == "Unrecognized Test Name"
    assert obs.numeric_value == 45.0
    assert obs.raw_unit == "mg/dL"
    assert obs.reference_range == "10 - 50"
    # Canonicalization is delegated to the authoritative resolver, not hardcoded in parser
    assert obs.canonical_name is None
    assert obs.is_known_biomarker is False


def test_loinc_fhir_provider_success_and_no_pii_transmitted() -> None:
    """Verify FHIR R4 $lookup parsing, provenance, and zero-PII outbound request."""
    captured_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured_urls.append(str(request.url))
        assert "Basic " in request.headers.get("Authorization", "")
        return httpx.Response(
            200,
            json={
                "resourceType": "Parameters",
                "parameter": [
                    {"name": "name", "valueString": "LOINC"},
                    {"name": "version", "valueString": "2.78"},
                    {"name": "display", "valueString": "Hemoglobin [Mass/volume] in Blood"},
                ],
            },
        )

    provider = LoincFhirBiomarkerProvider(
        base_url="https://fhir.loinc.org",
        username="test-user",
        password="test-password",
        transport=httpx.MockTransport(handler),
    )
    result = asyncio.run(provider.lookup_biomarker("718-7"))

    assert result.validation_status == DataValidationStatus.CURRENT_VERIFIED
    assert result.data is not None
    assert result.data.code == "718-7"
    assert result.data.display_name == "Hemoglobin [Mass/volume] in Blood"
    assert len(result.provenance) == 1
    assert result.provenance[0].license_name == "LOINC License (Regenstrief Institute)"
    assert result.provenance[0].commercial_use_allowed is True
    assert captured_urls == ["https://fhir.loinc.org/CodeSystem/$lookup?system=http%3A%2F%2Floinc.org&code=718-7"]


def test_loinc_fhir_provider_failure_modes() -> None:
    """Verify timeout, auth failure, rate limit, and malformed response handling."""
    def timeout_handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    p_timeout = LoincFhirBiomarkerProvider(
        base_url="https://fhir.loinc.org",
        username="u",
        password="p",
        transport=httpx.MockTransport(timeout_handler),
    )
    with pytest.raises(ProviderTimeoutError):
        asyncio.run(p_timeout.lookup_biomarker("718-7"))

    p_auth = LoincFhirBiomarkerProvider(
        base_url="https://fhir.loinc.org",
        username="u",
        password="bad",
        transport=httpx.MockTransport(lambda _r: httpx.Response(401)),
    )
    with pytest.raises(ProviderAuthError):
        asyncio.run(p_auth.lookup_biomarker("718-7"))

    p_rate = LoincFhirBiomarkerProvider(
        base_url="https://fhir.loinc.org",
        username="u",
        password="p",
        transport=httpx.MockTransport(lambda _r: httpx.Response(429)),
    )
    with pytest.raises(ProviderRateLimitError):
        asyncio.run(p_rate.lookup_biomarker("718-7"))

    p_invalid = LoincFhirBiomarkerProvider(
        base_url="https://fhir.loinc.org",
        username="u",
        password="p",
        transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={"unexpected": True})),
    )
    with pytest.raises(ProviderResponseValidationError):
        asyncio.run(p_invalid.lookup_biomarker("718-7"))


def test_unconfigured_reference_provider_and_registry_no_silent_fallback() -> None:
    """Unconfigured reference provider must raise ProviderUnavailableError, never fall back."""
    ref_provider = UnconfiguredReferenceIntervalProvider()
    with pytest.raises(ProviderUnavailableError):
        asyncio.run(ref_provider.get_reference_intervals("hemoglobin"))

    registry = ClinicalProviderRegistry(
        biomarker_provider=LoincFhirBiomarkerProvider(
            base_url=None, username=None, password=None
        ),
        reference_provider=ref_provider,
    )
    status = asyncio.run(registry.get_status_summary())
    assert status["biomarker"]["configured"] is False
    assert status["reference_interval"]["configured"] is False


def test_freshness_expired_and_conflicting_consensus() -> None:
    """Expired and conflicting external clinical records must never be silently accepted."""
    now = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
    expired_prov = SourceProvenance(
        source_name="Provider A",
        source_url="https://example.org/a",
        source_version="1.0",
        expires_at=now - timedelta(days=1),
        validation_status=DataValidationStatus.CURRENT_VERIFIED,
        license_name="Example License",
        commercial_use_allowed=True,
    )
    assert evaluate_freshness(expired_prov, now=now) == DataValidationStatus.EXPIRED

    status_exp, rec_exp, _, _ = resolve_multi_source_consensus(
        [(BiomarkerRecord(code="718-7", display_name="Hemoglobin"), expired_prov)],
        fingerprint_fn=lambda r: r.display_name,
        now=now,
    )
    assert status_exp == DataValidationStatus.EXPIRED
    assert rec_exp is None

    prov_a = SourceProvenance(
        source_name="Provider A",
        source_url="https://example.org/a",
        source_version="1.0",
        validation_status=DataValidationStatus.CURRENT_VERIFIED,
        license_name="License A",
        commercial_use_allowed=True,
    )
    prov_b = SourceProvenance(
        source_name="Provider B",
        source_url="https://example.org/b",
        source_version="2.0",
        validation_status=DataValidationStatus.CURRENT_VERIFIED,
        license_name="License B",
        commercial_use_allowed=True,
    )
    status_conf, rec_conf, provs, _ = resolve_multi_source_consensus(
        [
            (BiomarkerRecord(code="718-7", display_name="Hemoglobin A"), prov_a),
            (BiomarkerRecord(code="718-7", display_name="Hemoglobin B"), prov_b),
        ],
        fingerprint_fn=lambda r: r.display_name,
        now=now,
    )
    assert status_conf == DataValidationStatus.CONFLICTING
    assert rec_conf is None
    assert len(provs) == 2
