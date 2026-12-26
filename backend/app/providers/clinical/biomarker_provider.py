"""Biomarker terminology provider abstraction and LOINC FHIR R4 client."""

from __future__ import annotations

import abc
import base64
import re

import httpx
from pydantic import BaseModel, Field

from app.providers.clinical.base import (
    ClinicalDataProvider,
    ProviderAuthError,
    ProviderRateLimitError,
    ProviderResponseValidationError,
    ProviderResult,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.providers.clinical.source_metadata import DataValidationStatus, SourceProvenance


_LOINC_CODE_RE = re.compile(r"^\d+-\d+$")


class BiomarkerRecord(BaseModel):
    """External biomarker terminology record (non-PII)."""

    code: str
    display_name: str
    system: str = "http://loinc.org"
    properties: dict[str, str] = Field(default_factory=dict)


class BiomarkerProvider(ClinicalDataProvider, abc.ABC):
    """Abstract provider for canonical biomarker terminology lookup."""

    @abc.abstractmethod
    async def lookup_biomarker(self, label_or_code: str) -> ProviderResult[BiomarkerRecord]:
        """Look up biomarker terminology metadata without sending any patient data."""


class LoincFhirBiomarkerProvider(BiomarkerProvider):
    """
    HL7 FHIR R4 LOINC terminology client (https://fhir.loinc.org).
    Provides LOINC code/name lookup ONLY; does not provide clinical reference intervals.
    """

    def __init__(
        self,
        *,
        base_url: str | None,
        username: str | None,
        password: str | None,
        timeout_seconds: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/") if base_url else None
        self._username = username
        self._password = password
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    @property
    def provider_name(self) -> str:
        return "LOINC FHIR Terminology API"

    @property
    def is_configured(self) -> bool:
        return bool(self._base_url and self._username and self._password)

    def _auth_header(self) -> str:
        token = base64.b64encode(f"{self._username}:{self._password}".encode("utf-8")).decode("ascii")
        return f"Basic {token}"

    async def check_availability(self) -> bool:
        if not self.is_configured:
            return False
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout_seconds,
                transport=self._transport,
            ) as client:
                resp = await client.get(
                    f"{self._base_url}/metadata",
                    headers={"Authorization": self._auth_header(), "Accept": "application/fhir+json"},
                )
            return resp.status_code == 200
        except httpx.HTTPError:
            return False

    async def lookup_biomarker(self, label_or_code: str) -> ProviderResult[BiomarkerRecord]:
        if not self.is_configured:
            raise ProviderUnavailableError(
                self.provider_name,
                "LOINC FHIR credentials are not configured.",
            )

        cleaned = label_or_code.strip()
        if not _LOINC_CODE_RE.match(cleaned):
            return ProviderResult(
                data=None,
                validation_status=DataValidationStatus.UNAVAILABLE,
                reason="LOINC FHIR $lookup requires a valid LOINC code (e.g. 718-7).",
            )

        url = f"{self._base_url}/CodeSystem/$lookup"
        try:
            async with httpx.AsyncClient(
                timeout=self._timeout_seconds,
                transport=self._transport,
            ) as client:
                resp = await client.get(
                    url,
                    params={"system": "http://loinc.org", "code": cleaned},
                    headers={
                        "Authorization": self._auth_header(),
                        "Accept": "application/fhir+json",
                    },
                )
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(self.provider_name, "LOINC FHIR request timed out.") from exc
        except httpx.HTTPError as exc:
            raise ProviderUnavailableError(self.provider_name, "LOINC FHIR service unreachable.") from exc

        if resp.status_code in (401, 403):
            raise ProviderAuthError(
                self.provider_name,
                "LOINC FHIR authentication failed.",
                status_code=resp.status_code,
            )
        if resp.status_code == 429:
            raise ProviderRateLimitError(
                self.provider_name,
                "LOINC FHIR rate limit exceeded.",
                status_code=429,
            )
        if resp.status_code == 404:
            return ProviderResult(
                data=None,
                validation_status=DataValidationStatus.UNAVAILABLE,
                reason=f"LOINC code '{cleaned}' not found.",
            )
        if resp.status_code != 200:
            raise ProviderUnavailableError(
                self.provider_name,
                f"LOINC FHIR returned unexpected status {resp.status_code}.",
                status_code=resp.status_code,
            )

        try:
            payload = resp.json()
            if payload.get("resourceType") != "Parameters" or not isinstance(payload.get("parameter"), list):
                raise ValueError("Invalid FHIR Parameters resource")
            params = {p.get("name"): p for p in payload["parameter"] if isinstance(p, dict)}
            display_param = params.get("display") or {}
            display_name = display_param.get("valueString")
            if not isinstance(display_name, str) or not display_name.strip():
                raise ValueError("Missing display name in FHIR $lookup response")
            version_param = params.get("version") or {}
            source_version = str(version_param.get("valueString") or "LOINC-FHIR-R4")
        except (ValueError, KeyError, TypeError) as exc:
            raise ProviderResponseValidationError(
                self.provider_name,
                f"Malformed LOINC FHIR response: {exc}",
            ) from exc

        prov = SourceProvenance(
            source_name=self.provider_name,
            source_url=f"{self._base_url}/CodeSystem/$lookup?system=http://loinc.org&code={cleaned}",
            source_version=source_version,
            validation_status=DataValidationStatus.CURRENT_VERIFIED,
            license_name="LOINC License (Regenstrief Institute)",
            commercial_use_allowed=True,
        )
        return ProviderResult(
            data=BiomarkerRecord(code=cleaned, display_name=display_name.strip()),
            provenance=[prov],
            validation_status=DataValidationStatus.CURRENT_VERIFIED,
        )
