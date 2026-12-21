"""Service layer for Decimal-accurate, database-driven reference cost estimation."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models import DiagnosticPrice, MedicalService, MedicinePrice, ProcedurePrice, Source
from app.schemas.common import SourceSummary
from app.schemas.cost_estimate import (
    CostEstimateLineItem,
    CostEstimateRequest,
    CostEstimateResponse,
    CostEstimateSubtotals,
    CurrencyResolutionStatus,
    PricingScopeStatus,
    SourceMetadataStatus,
)
from app.utils.provenance import normalize_currency, resolve_pricing_scope, to_source_summary


PATIENT_PAYABLE_UNAVAILABLE_REASON = (
    "Hospital-specific billing rates, clinical treatment plans, and patient eligibility "
    "are unavailable; separate reference-tariff subtotals cannot be combined into a "
    "patient-payable total."
)
ESTIMATE_DISCLAIMER = (
    "Reference estimate computed strictly from database-stored source tariffs and MRPs. "
    "Separate pricing sources and currencies are never combined into a patient-payable bill, "
    "and this output is not a hospital quotation, clinical recommendation, or insurance approval."
)


def quantize_amount(value: Decimal) -> Decimal:
    """Round monetary Decimal amounts to 2 decimal places using ROUND_HALF_UP."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def quantize_inr(value: Decimal) -> Decimal:
    """Backward-compatible alias for quantize_amount."""
    return quantize_amount(value)


def _summarize_currency_totals(
    totals_by_currency: dict[str, Decimal],
    category_label: str,
    global_warnings: list[str],
) -> tuple[float | None, dict[str, float] | None]:
    """Return a scalar subtotal only when uniform currency applies; otherwise split by currency."""
    if not totals_by_currency:
        return None, None
    rounded_map = {
        curr: float(quantize_amount(amount))
        for curr, amount in sorted(totals_by_currency.items())
    }
    if len(rounded_map) == 1:
        return next(iter(rounded_map.values())), rounded_map

    currencies_list = ", ".join(sorted(rounded_map.keys()))
    msg = (
        f"Mixed currencies ({currencies_list}) detected in {category_label}; "
        "scalar subtotal is omitted to avoid combining different currencies."
    )
    if msg not in global_warnings:
        global_warnings.append(msg)
    return None, rounded_map


def calculate_cost_estimate(
    db: Session,
    payload: CostEstimateRequest,
) -> CostEstimateResponse:
    """Compute itemized reference costs from PostgreSQL records using Decimal math."""
    diag_ids = {
        str(item.item_id) for item in payload.items if item.item_type == "diagnostic"
    }
    proc_ids = {
        str(item.item_id) for item in payload.items if item.item_type == "procedure"
    }
    med_codes = {
        int(item.item_id) for item in payload.items if item.item_type == "medicine"
    }

    diag_map: dict[str, tuple[DiagnosticPrice, MedicalService, Source | None]] = {}
    if diag_ids:
        rows = db.execute(
            select(DiagnosticPrice, MedicalService, Source)
            .join(MedicalService, DiagnosticPrice.service_id == MedicalService.service_id)
            .outerjoin(Source, DiagnosticPrice.source_id == Source.source_id)
            .where(DiagnosticPrice.diagnostic_id.in_(diag_ids))
        ).all()
        for diag, svc, src in rows:
            diag_map[diag.diagnostic_id] = (diag, svc, src)

    proc_map: dict[str, tuple[ProcedurePrice, Source | None]] = {}
    if proc_ids:
        rows = db.execute(
            select(ProcedurePrice, Source)
            .outerjoin(Source, ProcedurePrice.source_id == Source.source_id)
            .where(ProcedurePrice.procedure_id.in_(proc_ids))
        ).all()
        for proc, src in rows:
            proc_map[proc.procedure_id] = (proc, src)

    med_map: dict[int, tuple[MedicinePrice, Source | None]] = {}
    if med_codes:
        rows = db.execute(
            select(MedicinePrice, Source)
            .outerjoin(Source, MedicinePrice.source_id == Source.source_id)
            .where(MedicinePrice.drug_code.in_(med_codes))
        ).all()
        for med, src in rows:
            med_map[med.drug_code] = (med, src)

    missing_items: list[dict[str, str]] = []
    for item in payload.items:
        if item.item_type == "diagnostic" and str(item.item_id) not in diag_map:
            missing_items.append({"item_type": "diagnostic", "item_id": str(item.item_id)})
        elif item.item_type == "procedure" and str(item.item_id) not in proc_map:
            missing_items.append({"item_type": "procedure", "item_id": str(item.item_id)})
        elif item.item_type == "medicine" and int(item.item_id) not in med_map:
            missing_items.append({"item_type": "medicine", "item_id": str(item.item_id)})

    if missing_items:
        raise AppException(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message="One or more requested reference items were not found.",
            details={"missing_items": missing_items},
        )

    line_items: list[CostEstimateLineItem] = []
    sources_by_id: dict[str, SourceSummary] = {}
    global_warnings: list[str] = []
    observed_currencies: set[str] = set()

    diag_totals_by_curr: dict[str, Decimal] = {}
    diag_calc_cnt = 0
    diag_unavail_cnt = 0

    proc_non_nabh_by_curr: dict[str, Decimal] = {}
    proc_non_nabh_calc_cnt = 0
    proc_nabh_by_curr: dict[str, Decimal] = {}
    proc_nabh_calc_cnt = 0
    proc_unavail_cnt = 0

    med_totals_by_curr: dict[str, Decimal] = {}
    med_calc_cnt = 0
    med_unavail_cnt = 0

    def _add_warning(item_warnings: list[str], message: str) -> None:
        item_warnings.append(message)
        if message not in global_warnings:
            global_warnings.append(message)

    def _resolve_source_and_scope(
        src: Source | None,
        source_id: str,
        item_warnings: list[str],
    ) -> tuple[str | None, SourceMetadataStatus, str | None, PricingScopeStatus]:
        if src is None:
            _add_warning(
                item_warnings,
                f"Source metadata for '{source_id}' was not found in the sources registry.",
            )
            source_name = None
            src_status: SourceMetadataStatus = "unavailable"
        else:
            if src.source_id not in sources_by_id:
                sources_by_id[src.source_id] = to_source_summary(src)
            source_name = src.source_name
            src_status = "available"

        scope, scope_status = resolve_pricing_scope(src)
        if scope_status == "unknown_unavailable":
            _add_warning(
                item_warnings,
                f"Pricing scope for source '{source_id}' is unavailable or unverified in source metadata.",
            )
        return source_name, src_status, scope, scope_status

    def _resolve_item_currency(
        raw_currency: str | None,
        label: str,
        item_warnings: list[str],
    ) -> str | None:
        curr = normalize_currency(raw_currency)
        if curr is None:
            _add_warning(
                item_warnings,
                f"{label} is missing currency metadata; monetary subtotal cannot be calculated.",
            )
            return None
        observed_currencies.add(curr)
        return curr

    for req_item in payload.items:
        item_warnings: list[str] = []

        if req_item.item_type == "diagnostic":
            diag, svc, src = diag_map[str(req_item.item_id)]
            src_name, src_status, scope, scope_status = _resolve_source_and_scope(
                src, diag.source_id, item_warnings
            )
            curr = _resolve_item_currency(
                diag.currency, f"Diagnostic '{diag.diagnostic_id}'", item_warnings
            )
            classification = (diag.price_type or "").strip() or "unknown_unavailable"

            if diag.is_price_missing or diag.price is None:
                diag_unavail_cnt += 1
                _add_warning(
                    item_warnings,
                    f"Diagnostic '{diag.diagnostic_id}' ({svc.service_name}) has no "
                    "source-listed price; preserved as unavailable rather than zero.",
                )
                line_items.append(
                    CostEstimateLineItem(
                        item_type="diagnostic",
                        item_id=diag.diagnostic_id,
                        description=svc.service_name,
                        quantity=float(req_item.quantity),
                        source_unit_price=None,
                        line_total=None,
                        currency=curr,
                        availability_status="missing_price",
                        pricing_classification=classification,
                        pricing_scope=scope,
                        pricing_scope_status=scope_status,
                        source_id=diag.source_id,
                        source_name=src_name,
                        source_metadata_status=src_status,
                        warnings=item_warnings,
                    )
                )
            elif curr is None:
                diag_unavail_cnt += 1
                unit_dec = quantize_amount(diag.price)
                line_items.append(
                    CostEstimateLineItem(
                        item_type="diagnostic",
                        item_id=diag.diagnostic_id,
                        description=svc.service_name,
                        quantity=float(req_item.quantity),
                        source_unit_price=float(unit_dec),
                        line_total=None,
                        currency=None,
                        availability_status="missing_currency",
                        pricing_classification=classification,
                        pricing_scope=scope,
                        pricing_scope_status=scope_status,
                        source_id=diag.source_id,
                        source_name=src_name,
                        source_metadata_status=src_status,
                        warnings=item_warnings,
                    )
                )
            else:
                unit_dec = quantize_amount(diag.price)
                line_dec = quantize_amount(unit_dec * req_item.quantity)
                prev = diag_totals_by_curr.get(curr, Decimal("0.00"))
                diag_totals_by_curr[curr] = quantize_amount(prev + line_dec)
                diag_calc_cnt += 1
                line_items.append(
                    CostEstimateLineItem(
                        item_type="diagnostic",
                        item_id=diag.diagnostic_id,
                        description=svc.service_name,
                        quantity=float(req_item.quantity),
                        source_unit_price=float(unit_dec),
                        line_total=float(line_dec),
                        currency=curr,
                        availability_status="available",
                        pricing_classification=classification,
                        pricing_scope=scope,
                        pricing_scope_status=scope_status,
                        source_id=diag.source_id,
                        source_name=src_name,
                        source_metadata_status=src_status,
                        warnings=item_warnings,
                    )
                )

        elif req_item.item_type == "procedure":
            proc, src = proc_map[str(req_item.item_id)]
            src_name, src_status, scope, scope_status = _resolve_source_and_scope(
                src, proc.source_id, item_warnings
            )
            curr = _resolve_item_currency(
                proc.currency, f"Procedure '{proc.procedure_id}'", item_warnings
            )
            classification = (proc.reference_classification or "").strip() or "unknown_unavailable"
            basis = req_item.procedure_rate_basis or "both"

            if proc.is_deleted_or_cross_ref:
                proc_unavail_cnt += 1
                _add_warning(
                    item_warnings,
                    f"Procedure '{proc.procedure_id}' ({proc.procedure_name}) is marked "
                    "deleted or cross-referenced in source data and excluded from totals.",
                )
                line_items.append(
                    CostEstimateLineItem(
                        item_type="procedure",
                        item_id=proc.procedure_id,
                        description=proc.procedure_name,
                        quantity=float(req_item.quantity),
                        procedure_rate_basis=basis,
                        non_nabh_unit_rate=None,
                        nabh_unit_rate=None,
                        non_nabh_line_total=None,
                        nabh_line_total=None,
                        currency=curr,
                        availability_status="excluded_deleted_or_cross_ref",
                        pricing_classification=classification,
                        pricing_scope=scope,
                        pricing_scope_status=scope_status,
                        source_id=proc.source_id,
                        source_name=src_name,
                        source_metadata_status=src_status,
                        warnings=item_warnings,
                    )
                )
            elif curr is None:
                proc_unavail_cnt += 1
                non_nabh_unit = (
                    quantize_amount(proc.non_nabh_rate) if proc.non_nabh_rate is not None else None
                )
                nabh_unit = quantize_amount(proc.nabh_rate) if proc.nabh_rate is not None else None
                line_items.append(
                    CostEstimateLineItem(
                        item_type="procedure",
                        item_id=proc.procedure_id,
                        description=proc.procedure_name,
                        quantity=float(req_item.quantity),
                        procedure_rate_basis=basis,
                        non_nabh_unit_rate=float(non_nabh_unit) if non_nabh_unit is not None else None,
                        nabh_unit_rate=float(nabh_unit) if nabh_unit is not None else None,
                        non_nabh_line_total=None,
                        nabh_line_total=None,
                        currency=None,
                        availability_status="missing_currency",
                        pricing_classification=classification,
                        pricing_scope=scope,
                        pricing_scope_status=scope_status,
                        source_id=proc.source_id,
                        source_name=src_name,
                        source_metadata_status=src_status,
                        warnings=item_warnings,
                    )
                )
            else:
                non_nabh_unit = (
                    quantize_amount(proc.non_nabh_rate) if proc.non_nabh_rate is not None else None
                )
                nabh_unit = quantize_amount(proc.nabh_rate) if proc.nabh_rate is not None else None

                non_nabh_line: Decimal | None = None
                nabh_line: Decimal | None = None

                want_non_nabh = basis in ("non_nabh", "both")
                want_nabh = basis in ("nabh", "both")

                if want_non_nabh and non_nabh_unit is not None:
                    non_nabh_line = quantize_amount(non_nabh_unit * req_item.quantity)
                    prev = proc_non_nabh_by_curr.get(curr, Decimal("0.00"))
                    proc_non_nabh_by_curr[curr] = quantize_amount(prev + non_nabh_line)
                    proc_non_nabh_calc_cnt += 1

                if want_nabh and nabh_unit is not None:
                    nabh_line = quantize_amount(nabh_unit * req_item.quantity)
                    prev = proc_nabh_by_curr.get(curr, Decimal("0.00"))
                    proc_nabh_by_curr[curr] = quantize_amount(prev + nabh_line)
                    proc_nabh_calc_cnt += 1
                    _add_warning(
                        item_warnings,
                        "NABH reference rate does not establish that any facility is NABH accredited.",
                    )

                any_calculated = (non_nabh_line is not None) or (nabh_line is not None)
                if not any_calculated:
                    proc_unavail_cnt += 1
                    status_str = "missing_procedure_rate"
                    _add_warning(
                        item_warnings,
                        f"Requested rate basis '{basis}' for procedure '{proc.procedure_id}' "
                        "has a NULL rate in source data.",
                    )
                else:
                    status_str = "available"
                    if (want_non_nabh and non_nabh_line is None) or (want_nabh and nabh_line is None):
                        _add_warning(
                            item_warnings,
                            f"One requested rate tier for procedure '{proc.procedure_id}' is NULL in source data.",
                        )

                line_items.append(
                    CostEstimateLineItem(
                        item_type="procedure",
                        item_id=proc.procedure_id,
                        description=proc.procedure_name,
                        quantity=float(req_item.quantity),
                        procedure_rate_basis=basis,
                        non_nabh_unit_rate=float(non_nabh_unit) if non_nabh_unit is not None else None,
                        nabh_unit_rate=float(nabh_unit) if nabh_unit is not None else None,
                        non_nabh_line_total=float(non_nabh_line) if non_nabh_line is not None else None,
                        nabh_line_total=float(nabh_line) if nabh_line is not None else None,
                        currency=curr,
                        availability_status=status_str,
                        pricing_classification=classification,
                        pricing_scope=scope,
                        pricing_scope_status=scope_status,
                        source_id=proc.source_id,
                        source_name=src_name,
                        source_metadata_status=src_status,
                        warnings=item_warnings,
                    )
                )

        else:  # medicine
            med, src = med_map[int(req_item.item_id)]
            src_name, src_status, scope, scope_status = _resolve_source_and_scope(
                src, med.source_id, item_warnings
            )
            curr = _resolve_item_currency(
                med.currency, f"Medicine drug_code={med.drug_code}", item_warnings
            )
            classification = (med.price_classification or "").strip() or "unknown_unavailable"
            mrp_dec = quantize_amount(med.mrp)

            if med.is_zero_mrp or mrp_dec == Decimal("0.00"):
                med_unavail_cnt += 1
                _add_warning(
                    item_warnings,
                    f"Medicine drug_code={med.drug_code} ({med.generic_name}, {med.unit_size}) "
                    "has MRP=0.00 in source; MRP is not published and does not mean the medicine is free.",
                )
                line_items.append(
                    CostEstimateLineItem(
                        item_type="medicine",
                        item_id=str(med.drug_code),
                        description=med.generic_name,
                        unit_size=med.unit_size,
                        quantity=float(req_item.quantity),
                        source_unit_price=float(mrp_dec),
                        line_total=None,
                        currency=curr,
                        availability_status="zero_mrp_not_published",
                        pricing_classification=classification,
                        pricing_scope=scope,
                        pricing_scope_status=scope_status,
                        source_id=med.source_id,
                        source_name=src_name,
                        source_metadata_status=src_status,
                        warnings=item_warnings,
                    )
                )
            elif curr is None:
                med_unavail_cnt += 1
                line_items.append(
                    CostEstimateLineItem(
                        item_type="medicine",
                        item_id=str(med.drug_code),
                        description=med.generic_name,
                        unit_size=med.unit_size,
                        quantity=float(req_item.quantity),
                        source_unit_price=float(mrp_dec),
                        line_total=None,
                        currency=None,
                        availability_status="missing_currency",
                        pricing_classification=classification,
                        pricing_scope=scope,
                        pricing_scope_status=scope_status,
                        source_id=med.source_id,
                        source_name=src_name,
                        source_metadata_status=src_status,
                        warnings=item_warnings,
                    )
                )
            else:
                line_dec = quantize_amount(mrp_dec * req_item.quantity)
                prev = med_totals_by_curr.get(curr, Decimal("0.00"))
                med_totals_by_curr[curr] = quantize_amount(prev + line_dec)
                med_calc_cnt += 1
                line_items.append(
                    CostEstimateLineItem(
                        item_type="medicine",
                        item_id=str(med.drug_code),
                        description=med.generic_name,
                        unit_size=med.unit_size,
                        quantity=float(req_item.quantity),
                        source_unit_price=float(mrp_dec),
                        line_total=float(line_dec),
                        currency=curr,
                        availability_status="available",
                        pricing_classification=classification,
                        pricing_scope=scope,
                        pricing_scope_status=scope_status,
                        source_id=med.source_id,
                        source_name=src_name,
                        source_metadata_status=src_status,
                        warnings=item_warnings,
                    )
                )

    diag_scalar, diag_by_curr = _summarize_currency_totals(
        diag_totals_by_curr, "diagnostics", global_warnings
    )
    proc_non_nabh_scalar, proc_non_nabh_by_curr_out = _summarize_currency_totals(
        proc_non_nabh_by_curr, "non-NABH procedures", global_warnings
    )
    proc_nabh_scalar, proc_nabh_by_curr_out = _summarize_currency_totals(
        proc_nabh_by_curr, "NABH procedures", global_warnings
    )
    med_scalar, med_by_curr_out = _summarize_currency_totals(
        med_totals_by_curr, "medicines", global_warnings
    )

    if len(observed_currencies) == 1:
        top_currency: str | None = next(iter(observed_currencies))
        currency_status: CurrencyResolutionStatus = "single_currency"
    elif len(observed_currencies) > 1:
        top_currency = None
        currency_status = "mixed_currencies"
        mixed_msg = (
            f"Multiple currencies ({', '.join(sorted(observed_currencies))}) appear across "
            "requested items; no single estimate currency applies."
        )
        if mixed_msg not in global_warnings:
            global_warnings.append(mixed_msg)
    else:
        top_currency = None
        currency_status = "unavailable"
        unavail_msg = "Currency metadata is unavailable across all requested records."
        if unavail_msg not in global_warnings:
            global_warnings.append(unavail_msg)

    return CostEstimateResponse(
        estimate_id=f"est_{uuid.uuid4().hex[:12]}",
        currency=top_currency,
        currency_status=currency_status,
        requested_items_count=len(payload.items),
        items=line_items,
        subtotals=CostEstimateSubtotals(
            diagnostics_reference_total=diag_scalar,
            diagnostics_reference_totals_by_currency=diag_by_curr,
            diagnostics_calculable_count=diag_calc_cnt,
            diagnostics_unavailable_count=diag_unavail_cnt,
            procedures_non_nabh_reference_total=proc_non_nabh_scalar,
            procedures_non_nabh_reference_totals_by_currency=proc_non_nabh_by_curr_out,
            procedures_non_nabh_calculable_count=proc_non_nabh_calc_cnt,
            procedures_nabh_reference_total=proc_nabh_scalar,
            procedures_nabh_reference_totals_by_currency=proc_nabh_by_curr_out,
            procedures_nabh_calculable_count=proc_nabh_calc_cnt,
            procedures_unavailable_count=proc_unavail_cnt,
            medicines_mrp_reference_total=med_scalar,
            medicines_mrp_reference_totals_by_currency=med_by_curr_out,
            medicines_calculable_count=med_calc_cnt,
            medicines_unavailable_count=med_unavail_cnt,
        ),
        patient_payable_total=None,
        patient_payable_unavailable_reason=PATIENT_PAYABLE_UNAVAILABLE_REASON,
        sources=list(sources_by_id.values()),
        warnings=global_warnings,
        disclaimer=ESTIMATE_DISCLAIMER,
    )
