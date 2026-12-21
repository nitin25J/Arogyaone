"""Service layer for evidence-based hospital facility comparison."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.models import (
    Accreditation,
    DoctorHospitalAffiliation,
    FacilityLocation,
    Hospital,
    Source,
)
from app.schemas.common import SourceSummary
from app.schemas.comparison import (
    FacilityComparisonItem,
    FacilityComparisonMatrix,
    FacilityComparisonRequest,
    FacilityComparisonResponse,
)
from app.services.facilities_service import _to_location_out
from app.utils.provenance import to_source_summary
from app.utils.search import parse_pipe_codes


UNAVAILABLE_COMPARISON_FIELDS = [
    "hospital_specific_diagnostic_prices",
    "hospital_specific_procedure_prices",
    "hospital_specific_medicine_prices",
    "verified_facility_service_catalogue",
    "doctor_affiliations",
    "accreditation_records",
    "verified_address_and_coordinates",
    "distance_or_proximity",
]


def compare_facilities(
    db: Session,
    payload: FacilityComparisonRequest,
) -> FacilityComparisonResponse:
    """Compare 2 to 5 facilities strictly on verified PostgreSQL attributes."""
    seen: set[str] = set()
    duplicates: list[str] = []
    for hid in payload.hospital_ids:
        if hid in seen and hid not in duplicates:
            duplicates.append(hid)
        seen.add(hid)

    if duplicates:
        raise AppException(
            status_code=400,
            code="BAD_REQUEST",
            message="Duplicate hospital_ids are not allowed in facility comparisons.",
            details={"duplicate_hospital_ids": duplicates},
        )

    rows = db.execute(
        select(Hospital, FacilityLocation, Source)
        .outerjoin(FacilityLocation, Hospital.hospital_id == FacilityLocation.hospital_id)
        .outerjoin(Source, Hospital.source_id == Source.source_id)
        .where(Hospital.hospital_id.in_(payload.hospital_ids))
    ).all()

    by_id = {hosp.hospital_id: (hosp, loc, src) for hosp, loc, src in rows}
    missing_ids = [hid for hid in payload.hospital_ids if hid not in by_id]
    if missing_ids:
        raise AppException(
            status_code=404,
            code="RESOURCE_NOT_FOUND",
            message="One or more requested facilities were not found.",
            details={"missing_hospital_ids": missing_ids},
        )

    accred_counts = dict(
        db.execute(
            select(Accreditation.hospital_id, func.count(Accreditation.accreditation_id))
            .where(Accreditation.hospital_id.in_(payload.hospital_ids))
            .group_by(Accreditation.hospital_id)
        ).all()
    )
    aff_counts = dict(
        db.execute(
            select(
                DoctorHospitalAffiliation.hospital_id,
                func.count(DoctorHospitalAffiliation.affiliation_id),
            )
            .where(DoctorHospitalAffiliation.hospital_id.in_(payload.hospital_ids))
            .group_by(DoctorHospitalAffiliation.hospital_id)
        ).all()
    )

    facilities: list[FacilityComparisonItem] = []
    sources_by_id: dict[str, SourceSummary] = {}
    spec_sets: list[set[str]] = []

    for hid in payload.hospital_ids:
        hosp, loc, src = by_id[hid]
        if src is not None and src.source_id not in sources_by_id:
            sources_by_id[src.source_id] = to_source_summary(src)

        current_codes = parse_pipe_codes(hosp.current_specialities)
        selected_codes = parse_pipe_codes(hosp.specialities_selected)
        upgraded_codes = parse_pipe_codes(hosp.upgraded_specialities)
        spec_sets.append(set(current_codes))

        acc_cnt = int(accred_counts.get(hid, 0))
        aff_cnt = int(aff_counts.get(hid, 0))

        facilities.append(
            FacilityComparisonItem(
                hospital_id=hosp.hospital_id,
                source_serial_no=hosp.source_serial_no,
                hospital_name=hosp.hospital_name,
                district=hosp.district,
                state=hosp.state,
                hospital_type=hosp.hospital_type,
                empanelment_type=hosp.empanelment_type,
                hospital_contact=hosp.hospital_contact,
                application_status=hosp.application_status,
                onboarded_convergence_scheme=hosp.onboarded_convergence_scheme,
                submitted_date=hosp.submitted_date,
                status_updated_date=hosp.status_updated_date,
                specialities_selected=selected_codes,
                current_specialities=current_codes,
                upgraded_specialities=upgraded_codes,
                has_upgraded_specialities=len(upgraded_codes) > 0,
                specialty_count=len(current_codes),
                location=_to_location_out(hosp, loc),
                accreditations_count=acc_cnt,
                accreditations_available=acc_cnt > 0,
                linked_professionals_count=aff_cnt,
                affiliations_available=aff_cnt > 0,
                source_id=hosp.source_id,
            )
        )

    shared_codes = sorted(set.intersection(*spec_sets)) if spec_sets else []
    shared_set = set(shared_codes)
    unique_by_hospital = {
        fac.hospital_id: sorted(set(fac.current_specialities) - shared_set)
        for fac in facilities
    }

    districts = sorted({fac.district for fac in facilities})
    states = sorted({fac.state for fac in facilities})
    hospital_types = sorted({fac.hospital_type for fac in facilities})
    empanelment_types = sorted({fac.empanelment_type for fac in facilities})

    notices = [
        "Hospital-specific diagnostic, procedure, and medicine prices are unavailable; this comparison does not rank facilities by cost or quality.",
        "Facility service availability cannot be inferred from the general medical-services catalog; only empaneled specialty codes are recorded.",
    ]
    if any(not f.location.has_coordinates for f in facilities):
        notices.append(
            "Street addresses, PIN codes, and geographic coordinates are NULL in facility_locations; distance/proximity comparison is unavailable."
        )
    if any(not f.accreditations_available for f in facilities):
        notices.append(
            "Verified NABH/NABL accreditation records are absent (0 rows); PM-JAY/CGHS empanelment does not establish accreditation."
        )
    if any(not f.affiliations_available for f in facilities):
        notices.append(
            "Doctor-to-hospital affiliation records are absent (0 rows); linked clinical staff counts are 0."
        )

    return FacilityComparisonResponse(
        facilities=facilities,
        comparison_matrix=FacilityComparisonMatrix(
            facility_count=len(facilities),
            districts=districts,
            same_district=len(districts) == 1,
            states=states,
            hospital_types=hospital_types,
            empanelment_types=empanelment_types,
            shared_specialty_codes=shared_codes,
            unique_specialty_codes_by_hospital=unique_by_hospital,
            ranking_applied=False,
        ),
        unavailable_comparison_fields=list(UNAVAILABLE_COMPARISON_FIELDS),
        data_coverage_notices=notices,
        sources=list(sources_by_id.values()),
    )
