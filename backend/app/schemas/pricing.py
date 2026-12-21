"""Pydantic schemas for diagnostic, CGHS procedure, and PMBI medicine reference prices."""

from datetime import date
from typing import Literal

from pydantic import BaseModel

from app.schemas.common import SourceSummary


PricingScopeStatus = Literal["verified", "unknown_unavailable"]


class DiagnosticPriceItem(BaseModel):
    """Reference diagnostic price joined with its service and source metadata."""

    diagnostic_id: str
    service_id: str
    service_name: str
    service_type: str
    category: str
    patient_guide: str
    price: float | None = None
    currency: str | None = None
    price_type: str
    price_scope: str | None = None
    pricing_scope_status: PricingScopeStatus = "unknown_unavailable"
    is_price_missing: bool
    price_status: str
    remarks: str | None = None
    effective_date: date | None = None
    source_id: str


class DiagnosticPriceDetail(DiagnosticPriceItem):
    """Single diagnostic reference price with full source metadata."""

    source: SourceSummary


class ProcedurePriceItem(BaseModel):
    """CGHS reference procedure rate entry with DB-backed scope metadata."""

    procedure_id: str
    cghs_sr_no: int
    procedure_name: str
    section: str
    non_nabh_rate: float | None = None
    nabh_rate: float | None = None
    currency: str | None = None
    remarks: str | None = None
    is_deleted_or_cross_ref: bool
    reference_classification: str
    tariff_scope: str | None = None
    pricing_scope_status: PricingScopeStatus = "unknown_unavailable"
    source_id: str


class ProcedurePriceDetail(ProcedurePriceItem):
    """Single procedure reference price with source provenance."""

    source: SourceSummary


class MedicinePriceItem(BaseModel):
    """PMBI generic medicine MRP reference entry with DB-backed scope metadata."""

    drug_code: int
    source_sr_no: int
    generic_name: str
    unit_size: str
    mrp: float
    currency: str | None = None
    is_zero_mrp: bool
    mrp_status: str
    mrp_notice: str | None = None
    price_classification: str
    pricing_scope: str | None = None
    pricing_scope_status: PricingScopeStatus = "unknown_unavailable"
    source_id: str


class MedicinePriceDetail(MedicinePriceItem):
    """Single PMBI medicine reference entry with source provenance."""

    source: SourceSummary
