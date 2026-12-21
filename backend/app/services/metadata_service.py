"""Service layer for dynamic database counts and capability summary."""

from sqlalchemy import asc, func, select
from sqlalchemy.orm import Session

from app.models import (
    Accreditation,
    DiagnosticPrice,
    Doctor,
    DoctorHospitalAffiliation,
    FacilityLocation,
    Hospital,
    MedicalService,
    MedicinePrice,
    ProcedurePrice,
    Source,
)
from app.schemas.metadata import DatasetCounts, DatasetCoverage, MetadataSummaryResponse


def get_metadata_summary(db: Session) -> MetadataSummaryResponse:
    """Compute dataset record counts and geographic coverage dynamically from PostgreSQL."""
    hospitals_cnt = int(db.execute(select(func.count(Hospital.hospital_id))).scalar_one())
    professionals_cnt = int(db.execute(select(func.count(Doctor.doctor_id))).scalar_one())
    services_cnt = int(db.execute(select(func.count(MedicalService.service_id))).scalar_one())
    diag_cnt = int(db.execute(select(func.count(DiagnosticPrice.diagnostic_id))).scalar_one())
    proc_cnt = int(db.execute(select(func.count(ProcedurePrice.procedure_id))).scalar_one())
    active_proc_cnt = int(
        db.execute(
            select(func.count(ProcedurePrice.procedure_id)).where(
                ProcedurePrice.is_deleted_or_cross_ref.is_(False)
            )
        ).scalar_one()
    )
    med_cnt = int(db.execute(select(func.count(MedicinePrice.drug_code))).scalar_one())
    priced_med_cnt = int(
        db.execute(
            select(func.count(MedicinePrice.drug_code)).where(
                MedicinePrice.is_zero_mrp.is_(False)
            )
        ).scalar_one()
    )
    zero_mrp_cnt = int(
        db.execute(
            select(func.count(MedicinePrice.drug_code)).where(
                MedicinePrice.is_zero_mrp.is_(True)
            )
        ).scalar_one()
    )
    aff_cnt = int(
        db.execute(select(func.count(DoctorHospitalAffiliation.affiliation_id))).scalar_one()
    )
    accred_cnt = int(
        db.execute(select(func.count(Accreditation.accreditation_id))).scalar_one()
    )
    sources_cnt = int(db.execute(select(func.count(Source.source_id))).scalar_one())

    states = list(
        db.execute(select(Hospital.state).distinct().order_by(asc(Hospital.state)))
        .scalars()
        .all()
    )
    districts_cnt = int(
        db.execute(select(func.count(func.distinct(Hospital.district)))).scalar_one()
    )
    coords_cnt = int(
        db.execute(
            select(func.count(FacilityLocation.hospital_id)).where(
                FacilityLocation.latitude.is_not(None),
                FacilityLocation.longitude.is_not(None),
            )
        ).scalar_one()
    )

    return MetadataSummaryResponse(
        counts=DatasetCounts(
            hospitals=hospitals_cnt,
            professionals=professionals_cnt,
            medical_services=services_cnt,
            diagnostic_prices=diag_cnt,
            procedure_prices=proc_cnt,
            active_procedure_prices=active_proc_cnt,
            medicine_prices=med_cnt,
            priced_medicines=priced_med_cnt,
            zero_mrp_medicines=zero_mrp_cnt,
            affiliations=aff_cnt,
            accreditations=accred_cnt,
            sources=sources_cnt,
        ),
        coverage=DatasetCoverage(
            hospital_states=states,
            hospital_districts_count=districts_cnt,
            facilities_with_coordinates=coords_cnt,
            affiliations_available=aff_cnt > 0,
            accreditations_available=accred_cnt > 0,
        ),
    )
