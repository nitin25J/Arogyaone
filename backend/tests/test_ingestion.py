"""Tests for Phase 3 CSV archive validation, parsing, dry-run, and safe-rerun ingestion."""

from datetime import date
from decimal import Decimal
import io
from pathlib import Path
import zipfile

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.base import Base
import app.models  # noqa: F401
from app.models import (
    Accreditation,
    DiagnosticPrice,
    DoctorHospitalAffiliation,
    MedicinePrice,
    ProcedurePrice,
    Source,
)
from app.services.dataset_ingestion import (
    IngestionValidationError,
    PartialDatabaseStateError,
    discover_archive_members,
    get_default_dataset_zip,
    parse_bool,
    parse_decimal,
    parse_nullable_date,
    parse_nullable_int,
    parse_nullable_text,
    parse_required_int,
    parse_required_text,
    run_apply,
    run_dry_run,
    validate_and_parse_archive,
)
from scripts import import_dataset as import_dataset_cli


def _write_zip(zip_path: Path, files: dict[str, str]) -> Path:
    with zipfile.ZipFile(zip_path, "w") as zf:
        for rel_path, content in files.items():
            zf.writestr(rel_path, content)
    return zip_path


def _minimal_valid_csv_bundle() -> dict[str, str]:
    """Build a minimal, valid 10-CSV bundle matching all model headers."""
    return {
        "data/sources.csv": (
            "source_id,source_name,original_url,collection_date,effective_date,source_type\n"
            "SRC_1,Test Registry,,2026-12-20,2024-02-01,government_registry\n"
        ),
        "data/hospitals.csv": (
            "hospital_id,source_serial_no,hospital_name,district,state,hospital_type,"
            "empanelment_type,hospital_contact,application_status,specialities_selected,"
            "current_specialities,upgraded_specialities,onboarded_convergence_scheme,"
            "submitted_date,status_updated_date,source_id\n"
            "HOSP_1,1,Test Hospital,Bhopal,MADHYA PRADESH,Public,PMJAY,9876543210,"
            "Hospital Approved for Empanelment,M1|M2,M1|M2,,false,,,SRC_1\n"
        ),
        "data/facility_locations.csv": (
            "hospital_id,address,locality,district,state,pin_code,latitude,longitude,source_id\n"
            "HOSP_1,,,Bhopal,MADHYA PRADESH,,,,SRC_1\n"
        ),
        "data/doctors.csv": (
            "doctor_id,hp_id,registration_number,doctor_name,doctor_category,"
            "registering_council,registration_year,source_note,source_id\n"
            "71-0001,71-0001,MP-100,Dr Test,Doctor (Allopathic),MPMC,,,SRC_1\n"
        ),
        "data/doctor_hospital_affiliations.csv": (
            "affiliation_id,doctor_id,hospital_id,affiliation_source,verification_status,source_id\n"
        ),
        "data/accreditations.csv": (
            "accreditation_id,hospital_id,accreditation_type,accreditation_number,"
            "valid_from,valid_to,source_id,verification_status\n"
        ),
        "data/medical_services.csv": (
            "service_id,service_type,category,service_name,patient_guide,source_id\n"
            "SVC_1,Laboratory,Vitamins,VITAMIN D,Vitamin test.,SRC_1\n"
        ),
        "data/diagnostic_prices.csv": (
            "diagnostic_id,service_id,price,currency,price_type,is_price_missing,"
            "remarks,source_id,effective_date\n"
            "DIAG_0042,SVC_1,,INR,reference_standard_rate,true,Charge not listed,SRC_1,\n"
        ),
        "data/procedure_prices.csv": (
            "procedure_id,cghs_sr_no,procedure_name,section,non_nabh_rate,nabh_rate,"
            "currency,remarks,is_deleted_or_cross_ref,reference_classification,source_id\n"
            "CGHS_0384,384,Deleted Procedure,Biopsies,,,INR,Deleted,true,cghs_reference_rate,SRC_1\n"
        ),
        "data/medicine_prices.csv": (
            "drug_code,source_sr_no,generic_name,unit_size,mrp,currency,"
            "is_zero_mrp,price_classification,source_id\n"
            "701,1,Test Drops,10 ml,0.00,INR,true,pmbi_reference_mrp,SRC_1\n"
            "702,2,Test Tab,10's,12.50,INR,false,pmbi_reference_mrp,SRC_1\n"
        ),
    }


def _create_sqlite_session_factory() -> sessionmaker[Session]:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


def test_primitive_parsers_strictness() -> None:
    """Verify strict type parsing and null conversion rules."""
    assert parse_required_text("HOSP23G02075", "hospital_id") == "HOSP23G02075"
    assert parse_nullable_text("", "remarks") is None
    assert parse_nullable_text("   ", "remarks") is None
    assert parse_required_int("42", "drug_code") == 42
    assert parse_nullable_int("", "registration_year") is None
    assert parse_decimal("10.32", "mrp") == Decimal("10.32")
    assert parse_decimal("", "price", nullable=True) is None
    assert parse_bool("true", "is_zero_mrp") is True
    assert parse_bool("FALSE", "is_zero_mrp") is False
    assert parse_nullable_date("2024-02-01", "effective_date") == date(2024, 2, 1)
    assert parse_nullable_date("", "effective_date") is None

    with pytest.raises(IngestionValidationError):
        parse_required_int("10.0", "drug_code")
    with pytest.raises(IngestionValidationError):
        parse_decimal("not-a-num", "mrp")
    with pytest.raises(IngestionValidationError):
        parse_bool("yes", "is_zero_mrp")
    with pytest.raises(IngestionValidationError):
        parse_nullable_date("01-02-2024", "effective_date")


def test_zip_discovery_detects_missing_and_duplicate_files(tmp_path: Path) -> None:
    """Verify archive discovery requires an exact single match per CSV."""
    bundle = _minimal_valid_csv_bundle()
    del bundle["data/sources.csv"]
    missing_zip = _write_zip(tmp_path / "missing.zip", bundle)
    with pytest.raises(IngestionValidationError, match="sources.csv"):
        discover_archive_members(missing_zip)

    dup_bundle = _minimal_valid_csv_bundle()
    dup_bundle["extra/sources.csv"] = dup_bundle["data/sources.csv"]
    dup_zip = _write_zip(tmp_path / "dup.zip", dup_bundle)
    with pytest.raises(IngestionValidationError, match="Expected exactly one"):
        discover_archive_members(dup_zip)


def test_header_validation_and_duplicate_pk_detection(tmp_path: Path) -> None:
    """Verify header mismatch and duplicate primary keys abort validation."""
    bad_header_bundle = _minimal_valid_csv_bundle()
    bad_header_bundle["data/sources.csv"] = "source_id,wrong_col\nSRC_1,x\n"
    bad_zip = _write_zip(tmp_path / "bad_header.zip", bad_header_bundle)
    with pytest.raises(IngestionValidationError, match="Header mismatch"):
        validate_and_parse_archive(bad_zip)

    dup_pk_bundle = _minimal_valid_csv_bundle()
    dup_pk_bundle["data/sources.csv"] += "SRC_1,Dup,,2026-12-20,,government_registry\n"
    dup_pk_zip = _write_zip(tmp_path / "dup_pk.zip", dup_pk_bundle)
    with pytest.raises(IngestionValidationError, match="Duplicate primary key"):
        validate_and_parse_archive(dup_pk_zip)


def test_foreign_key_and_flag_consistency_validation(tmp_path: Path) -> None:
    """Verify orphan FKs, zero-MRP flag, and deleted-procedure rate guards."""
    orphan_bundle = _minimal_valid_csv_bundle()
    orphan_bundle["data/hospitals.csv"] = orphan_bundle["data/hospitals.csv"].replace(
        "SRC_1", "SRC_MISSING"
    )
    orphan_zip = _write_zip(tmp_path / "orphan.zip", orphan_bundle)
    with pytest.raises(IngestionValidationError, match="Orphan source_id"):
        validate_and_parse_archive(orphan_zip)

    bad_mrp_bundle = _minimal_valid_csv_bundle()
    bad_mrp_bundle["data/medicine_prices.csv"] = bad_mrp_bundle["data/medicine_prices.csv"].replace(
        "0.00,INR,true", "0.00,INR,false"
    )
    bad_mrp_zip = _write_zip(tmp_path / "bad_mrp.zip", bad_mrp_bundle)
    with pytest.raises(IngestionValidationError, match="Zero-MRP flag mismatch"):
        validate_and_parse_archive(bad_mrp_zip)

    bad_proc_bundle = _minimal_valid_csv_bundle()
    bad_proc_bundle["data/procedure_prices.csv"] = (
        "procedure_id,cghs_sr_no,procedure_name,section,non_nabh_rate,nabh_rate,"
        "currency,remarks,is_deleted_or_cross_ref,reference_classification,source_id\n"
        "CGHS_0384,384,Deleted Procedure,Biopsies,100.00,,INR,Deleted,true,cghs_reference_rate,SRC_1\n"
    )
    bad_proc_zip = _write_zip(tmp_path / "bad_proc.zip", bad_proc_bundle)
    with pytest.raises(IngestionValidationError, match="non-null rates"):
        validate_and_parse_archive(bad_proc_zip)


def test_real_archive_dry_run_validates_without_db() -> None:
    """Verify --dry-run inspects the real ZIP archive cleanly without DB writes."""
    result = run_dry_run(get_default_dataset_zip())
    assert result["mode"] == "dry_run"
    assert result["status"] == "validated"
    assert result["database_modified"] is False
    assert result["pre_ingestion"]["files_validated"] == 10
    assert result["intended_inserts"]["doctor_hospital_affiliations"] == 0
    assert result["intended_inserts"]["accreditations"] == 0
    assert result["intended_total_inserts"] == sum(result["intended_inserts"].values())


def test_apply_preserves_nulls_flags_empty_tables_and_safe_rerun(tmp_path: Path) -> None:
    """Verify atomic import, NULL/zero-MRP preservation, safe rerun, and partial abort."""
    zip_path = _write_zip(tmp_path / "valid.zip", _minimal_valid_csv_bundle())
    session_factory = _create_sqlite_session_factory()

    with session_factory() as session:
        first_run = run_apply(session=session, zip_path=zip_path)
        assert first_run["status"] == "imported_and_reconciled"
        assert first_run["database_modified"] is True
        assert first_run["reconciliation"]["is_reconciled"] is True
        assert first_run["reconciliation"]["empty_tables"] == {
            "doctor_hospital_affiliations": 0,
            "accreditations": 0,
        }

        diag = session.execute(select(DiagnosticPrice)).scalar_one()
        assert diag.price is None
        assert diag.is_price_missing is True

        proc = session.execute(select(ProcedurePrice)).scalar_one()
        assert proc.is_deleted_or_cross_ref is True
        assert proc.non_nabh_rate is None and proc.nabh_rate is None

        zero_med = session.execute(
            select(MedicinePrice).where(MedicinePrice.drug_code == 701)
        ).scalar_one()
        assert zero_med.is_zero_mrp is True
        assert zero_med.mrp == Decimal("0.00")

        # Safe rerun must detect exact reconciliation and skip insertion
        second_run = run_apply(session=session, zip_path=zip_path)
        assert second_run["status"] == "already_imported_reconciled"
        assert second_run["database_modified"] is False
        assert second_run["inserted_total"] == 0

    # Partial DB state must abort without modifying existing rows
    partial_factory = _create_sqlite_session_factory()
    with partial_factory() as session:
        session.add(
            Source(
                source_id="SRC_1",
                source_name="Partial Only",
                original_url=None,
                collection_date=None,
                effective_date=None,
                source_type="government_registry",
            )
        )
        session.commit()

        with pytest.raises(PartialDatabaseStateError) as exc_info:
            run_apply(session=session, zip_path=zip_path)
        assert exc_info.value.recovery_report["database_modified"] is False
        assert session.execute(select(Source)).scalar_one().source_name == "Partial Only"


def test_non_empty_affiliations_and_accreditations_import_and_dataset_path_overrides(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify valid non-empty affiliations/accreditations import cleanly and DATASET_ZIP_PATH overrides work."""
    bundle = _minimal_valid_csv_bundle()
    bundle["data/doctor_hospital_affiliations.csv"] += (
        "AFF_1,71-0001,HOSP_1,Verified Registry,verified,SRC_1\n"
    )
    bundle["data/accreditations.csv"] += (
        "ACC_1,HOSP_1,NABH,NABH-123,2024-01-01,2027-01-01,SRC_1,verified\n"
    )
    custom_zip = _write_zip(tmp_path / "custom_populated.zip", bundle)

    # Configured env override
    monkeypatch.setenv("DATASET_ZIP_PATH", str(custom_zip))
    get_settings.cache_clear()
    try:
        assert get_default_dataset_zip() == custom_zip
        dry = run_dry_run()
        assert dry["pre_ingestion"]["warnings"] == []
        assert dry["intended_inserts"]["doctor_hospital_affiliations"] == 1
        assert dry["intended_inserts"]["accreditations"] == 1
        # CLI explicit --zip-path override
        assert import_dataset_cli.main(["--dry-run", "--zip-path", str(custom_zip)]) == 0
    finally:
        get_settings.cache_clear()

    session_factory = _create_sqlite_session_factory()
    with session_factory() as session:
        applied = run_apply(session=session, zip_path=custom_zip)
        assert applied["status"] == "imported_and_reconciled"
        assert applied["reconciliation"]["empty_tables"] == {
            "doctor_hospital_affiliations": 1,
            "accreditations": 1,
        }
        assert len(session.execute(select(DoctorHospitalAffiliation)).scalars().all()) == 1
        assert len(session.execute(select(Accreditation)).scalars().all()) == 1

    # Invalid date range in accreditations must fail validation
    bad_bundle = dict(bundle)
    bad_bundle["data/accreditations.csv"] = (
        "accreditation_id,hospital_id,accreditation_type,accreditation_number,"
        "valid_from,valid_to,source_id,verification_status\n"
        "ACC_1,HOSP_1,NABH,NABH-123,2027-01-01,2024-01-01,SRC_1,verified\n"
    )
    bad_zip = _write_zip(tmp_path / "bad_acc_dates.zip", bad_bundle)
    with pytest.raises(IngestionValidationError, match="Invalid accreditation date range"):
        validate_and_parse_archive(bad_zip)
