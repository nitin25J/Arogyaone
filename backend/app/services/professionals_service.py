"""Service layer for ABDM healthcare professionals search."""

from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models import Doctor, DoctorHospitalAffiliation, Hospital, Source
from app.schemas.common import PaginatedResponse, ResponseMeta
from app.schemas.professional import ProfessionalDetail, ProfessionalListItem
from app.services.search_engine import build_search_plan, normalize_search_query
from app.utils.pagination import build_pagination_meta
from app.utils.provenance import to_source_summary
from app.utils.search import escape_like


UNLINKED_NOTICE = (
    "Hospital affiliation data is not present in the current dataset; "
    "professionals are not linked to hospitals."
)

PROFESSIONAL_SORT_COLUMNS = {
    "doctor_name": Doctor.doctor_name,
    "registration_year": Doctor.registration_year,
}


def list_professionals(
    db: Session,
    *,
    q: str | None = None,
    category: str | None = None,
    registering_council: str | None = None,
    registration_year_min: int | None = None,
    registration_year_max: int | None = None,
    sort_by: str | None = None,
    sort_order: str = "asc",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[ProfessionalListItem]:
    """Query paginated healthcare professionals without fabricated hospital links."""
    if (
        registration_year_min is not None
        and registration_year_max is not None
        and registration_year_min > registration_year_max
    ):
        raise AppException(
            status_code=400,
            code="BAD_REQUEST",
            message="registration_year_min cannot exceed registration_year_max.",
        )

    filters = []
    cleaned_q = normalize_search_query(q)
    search_plan = None
    if cleaned_q is not None:
        search_plan = build_search_plan(
            db,
            query=cleaned_q,
            primary_col=Doctor.doctor_name,
            secondary_cols=(
                Doctor.registration_number,
                Doctor.registering_council,
                Doctor.doctor_category,
            ),
            primary_fuzzy=True,
            secondary_fuzzy_cols=(Doctor.registering_council,),
        )
        filters.append(search_plan.where_clause)

    if category and category.strip():
        filters.append(func.lower(Doctor.doctor_category) == category.strip().lower())
    if registering_council and registering_council.strip():
        pattern = f"%{escape_like(registering_council)}%"
        filters.append(Doctor.registering_council.ilike(pattern, escape="\\"))
    if registration_year_min is not None:
        filters.append(Doctor.registration_year >= registration_year_min)
    if registration_year_max is not None:
        filters.append(Doctor.registration_year <= registration_year_max)

    total_items = int(
        db.execute(select(func.count(Doctor.doctor_id)).where(*filters)).scalar_one()
    )

    if sort_by is None or sort_by == "relevance":
        if search_plan is not None:
            order_clauses = [
                desc(search_plan.relevance_expr),
                asc(Doctor.doctor_name),
                asc(Doctor.doctor_id),
            ]
        else:
            order_fn = asc if sort_order == "asc" else desc
            order_clauses = [order_fn(Doctor.doctor_name), asc(Doctor.doctor_id)]
    else:
        sort_col = PROFESSIONAL_SORT_COLUMNS[sort_by]
        primary_order = (
            asc(sort_col).nullslast() if sort_order == "asc" else desc(sort_col).nullslast()
        )
        order_clauses = [primary_order]
        if search_plan is not None:
            order_clauses.append(desc(search_plan.relevance_expr))
        order_clauses.append(asc(Doctor.doctor_id))

    docs = db.execute(
        select(Doctor)
        .where(*filters)
        .order_by(*order_clauses)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).scalars().all()

    doc_ids = [d.doctor_id for d in docs]
    affiliations_by_doc: dict[str, list[dict]] = {}
    if doc_ids:
        aff_rows = db.execute(
            select(DoctorHospitalAffiliation, Hospital.hospital_name)
            .join(Hospital, DoctorHospitalAffiliation.hospital_id == Hospital.hospital_id)
            .where(DoctorHospitalAffiliation.doctor_id.in_(doc_ids))
        ).all()
        for aff, hosp_name in aff_rows:
            affiliations_by_doc.setdefault(aff.doctor_id, []).append(
                {
                    "affiliation_id": aff.affiliation_id,
                    "hospital_id": aff.hospital_id,
                    "hospital_name": hosp_name,
                    "verification_status": aff.verification_status,
                    "source_id": aff.source_id,
                }
            )

    source_ids = sorted({d.source_id for d in docs})
    any_affiliations = any(len(v) > 0 for v in affiliations_by_doc.values())
    items = [
        ProfessionalListItem(
            doctor_id=d.doctor_id,
            hp_id=d.hp_id,
            registration_number=d.registration_number,
            doctor_name=d.doctor_name,
            doctor_category=d.doctor_category,
            registering_council=d.registering_council,
            registration_year=d.registration_year,
            source_note=d.source_note,
            hospital_affiliations=affiliations_by_doc.get(d.doctor_id, []),
            affiliations_available=len(affiliations_by_doc.get(d.doctor_id, [])) > 0,
            source_id=d.source_id,
        )
        for d in docs
    ]

    return PaginatedResponse[ProfessionalListItem](
        items=items,
        pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total_items),
        meta=ResponseMeta(
            source_ids=source_ids,
            notice=None if any_affiliations else UNLINKED_NOTICE,
        ),
    )


def get_professional_detail(db: Session, doctor_id: str) -> ProfessionalDetail:
    """Retrieve a single healthcare professional by ABDM doctor_id."""
    row = db.execute(
        select(Doctor, Source)
        .join(Source, Doctor.source_id == Source.source_id)
        .where(Doctor.doctor_id == doctor_id)
    ).first()

    if row is None:
        raise AppException(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message=f"Healthcare professional with id '{doctor_id}' was not found.",
        )

    doc, src = row
    aff_rows = db.execute(
        select(DoctorHospitalAffiliation, Hospital.hospital_name)
        .join(Hospital, DoctorHospitalAffiliation.hospital_id == Hospital.hospital_id)
        .where(DoctorHospitalAffiliation.doctor_id == doctor_id)
    ).all()
    affiliations = [
        {
            "affiliation_id": aff.affiliation_id,
            "hospital_id": aff.hospital_id,
            "hospital_name": hosp_name,
            "verification_status": aff.verification_status,
            "source_id": aff.source_id,
        }
        for aff, hosp_name in aff_rows
    ]

    return ProfessionalDetail(
        doctor_id=doc.doctor_id,
        hp_id=doc.hp_id,
        registration_number=doc.registration_number,
        doctor_name=doc.doctor_name,
        doctor_category=doc.doctor_category,
        registering_council=doc.registering_council,
        registration_year=doc.registration_year,
        source_note=doc.source_note,
        hospital_affiliations=affiliations,
        affiliations_available=len(affiliations) > 0,
        source=to_source_summary(src),
    )
