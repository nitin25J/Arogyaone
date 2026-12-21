"""Service layer for database-backed cross-entity search suggestions."""

from sqlalchemy import asc, desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Doctor, Hospital, MedicalService, MedicinePrice, ProcedurePrice
from app.schemas.search import (
    SearchSuggestionItem,
    SearchSuggestionsResponse,
    SuggestionEntityType,
)
from app.services.search_engine import (
    build_search_plan,
    classify_match_type,
    normalize_search_query,
)


DEFAULT_ENTITY_TYPES: tuple[SuggestionEntityType, ...] = (
    "facility",
    "professional",
    "service",
    "procedure",
    "medicine",
)


def get_search_suggestions(
    db: Session,
    *,
    q: str | None = None,
    entity_types: list[SuggestionEntityType] | None = None,
    limit: int = 10,
) -> SearchSuggestionsResponse:
    """Return deduplicated, relevance-ranked suggestions from actual PostgreSQL records."""
    cfg = get_settings()
    cleaned = normalize_search_query(q)
    if cleaned is None or len(cleaned) < cfg.suggestion_min_query_length:
        return SearchSuggestionsResponse(query=cleaned or "", items=[], total=0)

    selected_types = list(dict.fromkeys(entity_types)) if entity_types else list(DEFAULT_ENTITY_TYPES)
    candidates: list[tuple[float, str, str, SearchSuggestionItem]] = []

    if "facility" in selected_types:
        plan = build_search_plan(
            db,
            query=cleaned,
            primary_col=Hospital.hospital_name,
            secondary_cols=(Hospital.district,),
            primary_fuzzy=True,
        )
        rows = db.execute(
            select(
                Hospital.hospital_id,
                Hospital.hospital_name,
                Hospital.district,
                Hospital.hospital_type,
                Hospital.source_id,
                plan.relevance_expr.label("rel"),
            )
            .where(plan.where_clause)
            .order_by(desc("rel"), asc(Hospital.hospital_name), asc(Hospital.hospital_id))
            .limit(limit)
        ).all()
        for hid, name, dist, htype, src_id, rel in rows:
            score = float(rel)
            candidates.append(
                (
                    score,
                    name.lower(),
                    hid,
                    SearchSuggestionItem(
                        entity_type="facility",
                        entity_id=hid,
                        label=name,
                        subtitle=f"{dist} ({htype})",
                        source_id=src_id,
                        match_type=classify_match_type(score),
                    ),
                )
            )

    if "professional" in selected_types:
        plan = build_search_plan(
            db,
            query=cleaned,
            primary_col=Doctor.doctor_name,
            secondary_cols=(Doctor.registration_number, Doctor.registering_council),
            primary_fuzzy=True,
            secondary_fuzzy_cols=(Doctor.registering_council,),
        )
        rows = db.execute(
            select(
                Doctor.doctor_id,
                Doctor.doctor_name,
                Doctor.doctor_category,
                Doctor.source_id,
                plan.relevance_expr.label("rel"),
            )
            .where(plan.where_clause)
            .order_by(desc("rel"), asc(Doctor.doctor_name), asc(Doctor.doctor_id))
            .limit(limit)
        ).all()
        for did, name, cat, src_id, rel in rows:
            score = float(rel)
            candidates.append(
                (
                    score,
                    name.lower(),
                    did,
                    SearchSuggestionItem(
                        entity_type="professional",
                        entity_id=did,
                        label=name,
                        subtitle=cat,
                        source_id=src_id,
                        match_type=classify_match_type(score),
                    ),
                )
            )

    if "service" in selected_types:
        plan = build_search_plan(
            db,
            query=cleaned,
            primary_col=MedicalService.service_name,
            secondary_cols=(MedicalService.category, MedicalService.service_type),
            primary_fuzzy=True,
        )
        rows = db.execute(
            select(
                MedicalService.service_id,
                MedicalService.service_name,
                MedicalService.category,
                MedicalService.service_type,
                MedicalService.source_id,
                plan.relevance_expr.label("rel"),
            )
            .where(plan.where_clause)
            .order_by(desc("rel"), asc(MedicalService.service_name), asc(MedicalService.service_id))
            .limit(limit)
        ).all()
        for sid, name, cat, stype, src_id, rel in rows:
            score = float(rel)
            candidates.append(
                (
                    score,
                    name.lower(),
                    sid,
                    SearchSuggestionItem(
                        entity_type="service",
                        entity_id=sid,
                        label=name,
                        subtitle=f"{stype} - {cat}",
                        source_id=src_id,
                        match_type=classify_match_type(score),
                    ),
                )
            )

    if "procedure" in selected_types:
        plan = build_search_plan(
            db,
            query=cleaned,
            primary_col=ProcedurePrice.procedure_name,
            secondary_cols=(ProcedurePrice.section,),
            primary_fuzzy=True,
            secondary_fuzzy_cols=(ProcedurePrice.section,),
        )
        rows = db.execute(
            select(
                ProcedurePrice.procedure_id,
                ProcedurePrice.procedure_name,
                ProcedurePrice.section,
                ProcedurePrice.source_id,
                plan.relevance_expr.label("rel"),
            )
            .where(ProcedurePrice.is_deleted_or_cross_ref.is_(False), plan.where_clause)
            .order_by(desc("rel"), asc(ProcedurePrice.procedure_name), asc(ProcedurePrice.procedure_id))
            .limit(limit)
        ).all()
        for pid, name, section, src_id, rel in rows:
            score = float(rel)
            candidates.append(
                (
                    score,
                    name.lower(),
                    pid,
                    SearchSuggestionItem(
                        entity_type="procedure",
                        entity_id=pid,
                        label=name,
                        subtitle=section,
                        source_id=src_id,
                        match_type=classify_match_type(score),
                    ),
                )
            )

    if "medicine" in selected_types:
        plan = build_search_plan(
            db,
            query=cleaned,
            primary_col=MedicinePrice.generic_name,
            secondary_cols=(MedicinePrice.unit_size,),
            primary_fuzzy=True,
            secondary_fuzzy_cols=(MedicinePrice.unit_size,),
        )
        rows = db.execute(
            select(
                MedicinePrice.drug_code,
                MedicinePrice.generic_name,
                MedicinePrice.unit_size,
                MedicinePrice.source_id,
                plan.relevance_expr.label("rel"),
            )
            .where(plan.where_clause)
            .order_by(desc("rel"), asc(MedicinePrice.generic_name), asc(MedicinePrice.drug_code))
            .limit(limit)
        ).all()
        for dcode, name, usize, src_id, rel in rows:
            score = float(rel)
            eid = str(dcode)
            candidates.append(
                (
                    score,
                    name.lower(),
                    eid,
                    SearchSuggestionItem(
                        entity_type="medicine",
                        entity_id=eid,
                        label=name,
                        subtitle=usize,
                        source_id=src_id,
                        match_type=classify_match_type(score),
                    ),
                )
            )

    candidates.sort(key=lambda item: (-item[0], item[1], item[2]))

    seen_keys: set[tuple[str, str]] = set()
    final_items: list[SearchSuggestionItem] = []
    for _, _, _, item in candidates:
        dedup_key = (item.entity_type, item.entity_id)
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)
        final_items.append(item)
        if len(final_items) >= limit:
            break

    return SearchSuggestionsResponse(
        query=cleaned,
        items=final_items,
        total=len(final_items),
    )
