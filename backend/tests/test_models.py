"""Schema, CSV-header parity, constraint, and Alembic metadata tests."""

import csv
import io
from pathlib import Path
import zipfile

from alembic.config import Config
from alembic.script import ScriptDirectory

from app.db.base import Base
import app.models  # noqa: F401


BACKEND_DIR = Path(__file__).resolve().parents[1]
DATASET_ZIP = BACKEND_DIR.parent / "Dataset" / "Arogyaone_Final_Dataset.zip"

EXPECTED_DATASET_TABLES = {
    "sources",
    "hospitals",
    "facility_locations",
    "doctors",
    "doctor_hospital_affiliations",
    "accreditations",
    "medical_services",
    "diagnostic_prices",
    "procedure_prices",
    "medicine_prices",
}

EXPECTED_CLINICAL_TABLES = {
    "clinical_sources",
    "canonical_specialties",
    "symptom_concepts",
    "symptom_specialty_mappings",
    "emergency_red_flag_rules",
    "clinical_review_audit_log",
    "facility_specialty_code_dictionary",
}

EXPECTED_TABLES = EXPECTED_DATASET_TABLES | EXPECTED_CLINICAL_TABLES


def test_all_ten_tables_registered_on_metadata() -> None:
    """Verify Base.metadata contains exactly the ten approved tables."""
    assert set(Base.metadata.tables.keys()) == EXPECTED_TABLES


def test_model_columns_match_actual_csv_headers() -> None:
    """Verify every SQLAlchemy model's columns match its exact CSV header set."""
    assert DATASET_ZIP.exists(), f"Dataset archive missing at {DATASET_ZIP}"

    with zipfile.ZipFile(DATASET_ZIP, "r") as zf:
        csv_files = [n for n in zf.namelist() if n.endswith(".csv")]
        assert len(csv_files) == 10

        for name in csv_files:
            table_name = name.rsplit("/", 1)[-1].replace(".csv", "")
            with zf.open(name) as raw_file:
                reader = csv.reader(io.TextIOWrapper(raw_file, encoding="utf-8-sig"))
                csv_headers = next(reader)

            table = Base.metadata.tables[table_name]
            db_enriched = {"pricing_scope"} if table_name == "sources" else set()
            model_columns = [col.name for col in table.columns if col.name not in db_enriched]
            assert set(model_columns) == set(csv_headers), (
                f"Column mismatch in {table_name}: model={model_columns} vs csv={csv_headers}"
            )
            assert len(model_columns) == len(csv_headers)

    assert "pricing_scope" in {col.name for col in Base.metadata.tables["sources"].columns}
    assert len(EXPECTED_CLINICAL_TABLES) == 7


def test_foreign_keys_use_restrict_on_delete() -> None:
    """Verify foreign keys enforce historical integrity via RESTRICT."""
    fk_count = 0
    for table in Base.metadata.tables.values():
        for fk in table.foreign_keys:
            fk_count += 1
            assert fk.ondelete == "RESTRICT", (
                f"Expected RESTRICT on {table.name}.{fk.parent.name}, got {fk.ondelete}"
            )
    assert fk_count >= 13


def test_required_indexes_and_constraints_exist() -> None:
    """Verify key check constraints, unique constraints, and B-tree indexes exist."""
    tables = Base.metadata.tables

    # Check non-redundant unique & check constraints
    diag_checks = {c.name for c in tables["diagnostic_prices"].constraints}
    assert "ck_diagnostic_prices_price_missing_consistency" in diag_checks

    med_checks = {c.name for c in tables["medicine_prices"].constraints}
    assert "ck_medicine_prices_zero_mrp_consistency" in med_checks

    proc_checks = {c.name for c in tables["procedure_prices"].constraints}
    assert "ck_procedure_prices_deleted_proc_null_rates" in proc_checks

    # Check required B-tree indexes
    hospital_indexes = {idx.name for idx in tables["hospitals"].indexes}
    assert {
        "ix_hospitals_district",
        "ix_hospitals_hospital_type",
        "ix_hospitals_empanelment_type",
        "ix_hospitals_source_id",
    }.issubset(hospital_indexes)

    doctor_indexes = {idx.name for idx in tables["doctors"].indexes}
    assert {
        "ix_doctors_doctor_name",
        "ix_doctors_doctor_category",
        "ix_doctors_source_id",
    }.issubset(doctor_indexes)

    med_indexes = {idx.name for idx in tables["medicine_prices"].indexes}
    assert {"ix_medicine_prices_generic_name", "ix_medicine_prices_source_id"}.issubset(
        med_indexes
    )


def test_alembic_single_head_revision_exists() -> None:
    """Verify Alembic configuration loads with a single head revision."""
    alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    script_dir = ScriptDirectory.from_config(alembic_cfg)
    heads = script_dir.get_heads()
    assert heads == ["ce1c86df94c5"]
