"""Pydantic schemas for medical diagnostic services."""

from datetime import date

from pydantic import BaseModel

from app.schemas.common import SourceSummary


class EmbeddedDiagnosticPrice(BaseModel):
    """Reference diagnostic price joined 1:1 with a medical service."""

    diagnostic_id: str
    price: float | None = None
    currency: str | None = None
    price_type: str
    is_price_missing: bool
    price_status: str
    remarks: str | None = None
    effective_date: date | None = None


class MedicalServiceListItem(BaseModel):
    """Laboratory or radiology service catalog entry."""

    service_id: str
    service_type: str
    category: str
    service_name: str
    patient_guide: str
    diagnostic_price: EmbeddedDiagnosticPrice | None = None
    source_id: str


class MedicalServiceDetail(BaseModel):
    """Detailed medical service record with reference price and provenance."""

    service_id: str
    service_type: str
    category: str
    service_name: str
    patient_guide: str
    diagnostic_price: EmbeddedDiagnosticPrice | None = None
    source: SourceSummary
