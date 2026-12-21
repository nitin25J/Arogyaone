"""Pydantic v2 request and response schemas for reference-based cost estimation."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import SourceSummary


EstimateItemType = Literal["diagnostic", "procedure", "medicine"]
ProcedureRateBasis = Literal["nabh", "non_nabh", "both"]
AvailabilityStatus = Literal[
    "available",
    "missing_price",
    "missing_currency",
    "zero_mrp_not_published",
    "excluded_deleted_or_cross_ref",
    "missing_procedure_rate",
]
CurrencyResolutionStatus = Literal["single_currency", "mixed_currencies", "unavailable"]
PricingScopeStatus = Literal["verified", "unknown_unavailable"]
SourceMetadataStatus = Literal["available", "unavailable"]


class CostEstimateItemRequest(BaseModel):
    """Single requested healthcare item using database identifiers only."""

    model_config = ConfigDict(extra="forbid")

    item_type: EstimateItemType
    item_id: str | int = Field(
        description="Database primary key (diagnostic_id, procedure_id, or integer drug_code)",
    )
    quantity: Decimal = Field(
        gt=Decimal("0"),
        le=Decimal("1000"),
        allow_inf_nan=False,
        description="Positive quantity (pack/unit count for medicines)",
    )
    procedure_rate_basis: ProcedureRateBasis | None = Field(
        default=None,
        description="Applicable only to procedure items: nabh, non_nabh, or both",
    )

    @model_validator(mode="after")
    def validate_item_rules(self) -> "CostEstimateItemRequest":
        """Validate item_id format and procedure_rate_basis applicability."""
        if self.item_type == "medicine":
            try:
                if isinstance(self.item_id, bool):
                    raise ValueError("Boolean is not a valid drug_code")
                parsed_code = int(str(self.item_id).strip())
            except ValueError as exc:
                raise ValueError("Medicine item_id must be a positive integer drug_code.") from exc
            if parsed_code <= 0:
                raise ValueError("Medicine drug_code must be a positive integer.")
            self.item_id = parsed_code
        else:
            cleaned_id = str(self.item_id).strip()
            if not cleaned_id:
                raise ValueError("item_id cannot be empty.")
            self.item_id = cleaned_id

        if self.item_type != "procedure" and self.procedure_rate_basis is not None:
            raise ValueError(
                "procedure_rate_basis is only valid when item_type is 'procedure'."
            )
        return self


class CostEstimateRequest(BaseModel):
    """Request payload for POST /api/v1/cost-estimates."""

    model_config = ConfigDict(extra="forbid")

    items: list[CostEstimateItemRequest] = Field(
        min_length=1,
        max_length=50,
        description="List of 1 to 50 reference items to estimate",
    )


class CostEstimateLineItem(BaseModel):
    """Itemized reference-cost calculation result for a single requested item."""

    item_type: EstimateItemType
    item_id: str
    description: str
    unit_size: str | None = None
    quantity: float
    procedure_rate_basis: ProcedureRateBasis | None = None
    source_unit_price: float | None = None
    non_nabh_unit_rate: float | None = None
    nabh_unit_rate: float | None = None
    line_total: float | None = None
    non_nabh_line_total: float | None = None
    nabh_line_total: float | None = None
    currency: str | None = None
    availability_status: AvailabilityStatus
    pricing_classification: str
    pricing_scope: str | None = None
    pricing_scope_status: PricingScopeStatus
    source_id: str
    source_name: str | None = None
    source_metadata_status: SourceMetadataStatus
    warnings: list[str] = Field(default_factory=list)


class CostEstimateSubtotals(BaseModel):
    """Separated reference-tariff subtotals (never combined into a patient bill or across currencies)."""

    diagnostics_reference_total: float | None = None
    diagnostics_reference_totals_by_currency: dict[str, float] | None = None
    diagnostics_calculable_count: int = 0
    diagnostics_unavailable_count: int = 0
    procedures_non_nabh_reference_total: float | None = None
    procedures_non_nabh_reference_totals_by_currency: dict[str, float] | None = None
    procedures_non_nabh_calculable_count: int = 0
    procedures_nabh_reference_total: float | None = None
    procedures_nabh_reference_totals_by_currency: dict[str, float] | None = None
    procedures_nabh_calculable_count: int = 0
    procedures_unavailable_count: int = 0
    medicines_mrp_reference_total: float | None = None
    medicines_mrp_reference_totals_by_currency: dict[str, float] | None = None
    medicines_calculable_count: int = 0
    medicines_unavailable_count: int = 0


class CostEstimateResponse(BaseModel):
    """Structured reference-cost estimate preserving pricing-source and currency boundaries."""

    estimate_id: str
    currency: str | None = None
    currency_status: CurrencyResolutionStatus
    rounding_policy: str = "ROUND_HALF_UP (2 decimal places)"
    requested_items_count: int
    items: list[CostEstimateLineItem]
    subtotals: CostEstimateSubtotals
    patient_payable_total: float | None = None
    patient_payable_unavailable_reason: str
    sources: list[SourceSummary]
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str
