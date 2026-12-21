"""Service layer for hospital facility discovery and facet metadata."""

from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models import (
    Accreditation,
    Doctor,
    DoctorHospitalAffiliation,
    FacilityLocation,
    Hospital,
    Source,
)
from app.schemas.common import PaginatedResponse, ResponseMeta
from app.schemas.facility import (
    FacilityDetail,
    FacilityFacetsResponse,
    FacilityListItem,
    FacilityLocationOut,
)
from app.services.search_engine import build_search_plan, normalize_search_query
from app.utils.pagination import build_pagination_meta
from app.utils.provenance import to_source_summary
from app.utils.search import escape_like, parse_pipe_codes


FACILITY_SORT_COLUMNS = {
    "hospital_name": Hospital.hospital_name,
    "district": Hospital.district,
    "source_serial_no": Hospital.source_serial_no,
}


def _to_location_out(
    hospital: Hospital,
    location: FacilityLocation | None,
) -> FacilityLocationOut:
    lat = float(location.latitude) if location and location.latitude is not None else None
    lng = float(location.longitude) if location and location.longitude is not None else None
    return FacilityLocationOut(
        address=location.address if location else None,
        locality=location.locality if location else None,
        district=location.district if location else hospital.district,
        state=location.state if location else hospital.state,
        pin_code=location.pin_code if location else None,
        latitude=lat,
        longitude=lng,
        has_coordinates=(lat is not None and lng is not None),
    )


def list_facilities(
    db: Session,
    *,
    q: str | None = None,
    district: str | None = None,
    state: str | None = None,
    hospital_type: str | None = None,
    empanelment_type: str | None = None,
    specialty_codes: list[str] | None = None,
    has_upgrades: bool | None = None,
    sort_by: str | None = None,
    sort_order: str = "asc",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[FacilityListItem]:
    """Query paginated facilities joined 1:1 with facility_locations."""
    filters = []
    cleaned_q = normalize_search_query(q)
    search_plan = None
    if cleaned_q is not None:
        search_plan = build_search_plan(
            db,
            query=cleaned_q,
            primary_col=Hospital.hospital_name,
            secondary_cols=(
                Hospital.district,
                Hospital.state,
                Hospital.hospital_type,
                Hospital.empanelment_type,
            ),
            primary_fuzzy=True,
        )
        filters.append(search_plan.where_clause)

    if district and district.strip():
        filters.append(func.lower(Hospital.district) == district.strip().lower())
    if state and state.strip():
        filters.append(func.lower(Hospital.state) == state.strip().lower())
    if hospital_type and hospital_type.strip():
        filters.append(func.lower(Hospital.hospital_type) == hospital_type.strip().lower())
    if empanelment_type and empanelment_type.strip():
        filters.append(
            func.lower(Hospital.empanelment_type) == empanelment_type.strip().lower()
        )
    if has_upgrades is True:
        filters.append(Hospital.upgraded_specialities.is_not(None))
    elif has_upgrades is False:
        filters.append(Hospital.upgraded_specialities.is_(None))
    if specialty_codes:
        padded_col = func.concat("|", Hospital.current_specialities, "|")
        for raw_code in specialty_codes:
            cleaned = raw_code.strip().upper()
            if cleaned:
                filters.append(padded_col.ilike(f"%|{escape_like(cleaned)}|%", escape="\\"))

    count_stmt = select(func.count(Hospital.hospital_id)).where(*filters)
    total_items = int(db.execute(count_stmt).scalar_one())

    if sort_by is None or sort_by == "relevance":
        if search_plan is not None:
            order_clauses = [
                desc(search_plan.relevance_expr),
                asc(Hospital.hospital_name),
                asc(Hospital.hospital_id),
            ]
        else:
            order_fn = asc if sort_order == "asc" else desc
            order_clauses = [order_fn(Hospital.hospital_name), asc(Hospital.hospital_id)]
    else:
        sort_col = FACILITY_SORT_COLUMNS[sort_by]
        primary_order = asc(sort_col) if sort_order == "asc" else desc(sort_col)
        order_clauses = [primary_order]
        if search_plan is not None:
            order_clauses.append(desc(search_plan.relevance_expr))
        order_clauses.append(asc(Hospital.hospital_id))

    data_stmt = (
        select(Hospital, FacilityLocation)
        .outerjoin(FacilityLocation, Hospital.hospital_id == FacilityLocation.hospital_id)
        .where(*filters)
        .order_by(*order_clauses)
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    rows = db.execute(data_stmt).all()

    items: list[FacilityListItem] = []
    source_ids: set[str] = set()
    for hosp, loc in rows:
        source_ids.add(hosp.source_id)
        items.append(
            FacilityListItem(
                hospital_id=hosp.hospital_id,
                source_serial_no=hosp.source_serial_no,
                hospital_name=hosp.hospital_name,
                hospital_type=hosp.hospital_type,
                empanelment_type=hosp.empanelment_type,
                hospital_contact=hosp.hospital_contact,
                application_status=hosp.application_status,
                current_specialities=parse_pipe_codes(hosp.current_specialities),
                upgraded_specialities=parse_pipe_codes(hosp.upgraded_specialities),
                onboarded_convergence_scheme=hosp.onboarded_convergence_scheme,
                location=_to_location_out(hosp, loc),
                source_id=hosp.source_id,
            )
        )

    return PaginatedResponse[FacilityListItem](
        items=items,
        pagination=build_pagination_meta(page=page, page_size=page_size, total_items=total_items),
        meta=ResponseMeta(source_ids=sorted(source_ids)),
    )


def get_facility_facets(db: Session) -> FacilityFacetsResponse:
    """Derive distinct filter facets dynamically from PostgreSQL."""
    districts = db.execute(
        select(Hospital.district).distinct().order_by(asc(Hospital.district))
    ).scalars().all()
    states = db.execute(
        select(Hospital.state).distinct().order_by(asc(Hospital.state))
    ).scalars().all()
    hospital_types = db.execute(
        select(Hospital.hospital_type).distinct().order_by(asc(Hospital.hospital_type))
    ).scalars().all()
    empanelment_types = db.execute(
        select(Hospital.empanelment_type).distinct().order_by(asc(Hospital.empanelment_type))
    ).scalars().all()
    raw_specs = db.execute(select(Hospital.current_specialities)).scalars().all()

    code_set: set[str] = set()
    for spec_str in raw_specs:
        code_set.update(parse_pipe_codes(spec_str))

    return FacilityFacetsResponse(
        districts=list(districts),
        states=list(states),
        hospital_types=list(hospital_types),
        empanelment_types=list(empanelment_types),
        specialty_codes=sorted(code_set),
    )


def get_facility_detail(db: Session, hospital_id: str) -> FacilityDetail:
    """Retrieve a single facility with location, source, and verified links."""
    row = db.execute(
        select(Hospital, FacilityLocation, Source)
        .outerjoin(FacilityLocation, Hospital.hospital_id == FacilityLocation.hospital_id)
        .join(Source, Hospital.source_id == Source.source_id)
        .where(Hospital.hospital_id == hospital_id)
    ).first()

    if row is None:
        raise AppException(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message=f"Facility with id '{hospital_id}' was not found.",
        )

    hosp, loc, src = row

    accred_rows = db.execute(
        select(Accreditation).where(Accreditation.hospital_id == hospital_id)
    ).scalars().all()
    accreditations = [
        {
            "accreditation_id": a.accreditation_id,
            "accreditation_type": a.accreditation_type,
            "accreditation_number": a.accreditation_number,
            "valid_from": a.valid_from.isoformat() if a.valid_from else None,
            "valid_to": a.valid_to.isoformat() if a.valid_to else None,
            "verification_status": a.verification_status,
            "source_id": a.source_id,
        }
        for a in accred_rows
    ]

    aff_rows = db.execute(
        select(DoctorHospitalAffiliation, Doctor)
        .join(Doctor, DoctorHospitalAffiliation.doctor_id == Doctor.doctor_id)
        .where(DoctorHospitalAffiliation.hospital_id == hospital_id)
    ).all()
    linked_professionals = [
        {
            "affiliation_id": aff.affiliation_id,
            "doctor_id": doc.doctor_id,
            "doctor_name": doc.doctor_name,
            "doctor_category": doc.doctor_category,
            "verification_status": aff.verification_status,
            "source_id": aff.source_id,
        }
        for aff, doc in aff_rows
    ]

    return FacilityDetail(
        hospital_id=hosp.hospital_id,
        source_serial_no=hosp.source_serial_no,
        hospital_name=hosp.hospital_name,
        hospital_type=hosp.hospital_type,
        empanelment_type=hosp.empanelment_type,
        hospital_contact=hosp.hospital_contact,
        application_status=hosp.application_status,
        specialities_selected=parse_pipe_codes(hosp.specialities_selected),
        current_specialities=parse_pipe_codes(hosp.current_specialities),
        upgraded_specialities=parse_pipe_codes(hosp.upgraded_specialities),
        onboarded_convergence_scheme=hosp.onboarded_convergence_scheme,
        submitted_date=hosp.submitted_date,
        status_updated_date=hosp.status_updated_date,
        location=_to_location_out(hosp, loc),
        accreditations=accreditations,
        accreditations_available=len(accreditations) > 0,
        linked_professionals=linked_professionals,
        affiliations_available=len(linked_professionals) > 0,
        source=to_source_summary(src),
    )
