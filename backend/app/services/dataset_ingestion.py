"""Validated CSV archive discovery, ingestion, and row-level PostgreSQL reconciliation."""

from __future__ import annotations

from collections.abc import Callable
import csv
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
import io
from pathlib import Path
from typing import Any
import zipfile

from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import Base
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


def get_default_dataset_zip() -> Path:
    """Resolve the dataset archive path from centralized application configuration."""
    return get_settings().get_dataset_zip_path()


class IngestionValidationError(ValueError):
    """Raised when archive discovery, CSV headers, parsing, or FK checks fail."""


class PartialDatabaseStateError(RuntimeError):
    """Raised when target tables contain partial or mismatched records before apply."""

    def __init__(self, message: str, recovery_report: dict[str, Any]) -> None:
        super().__init__(message)
        self.recovery_report = recovery_report


# ---------------------------------------------------------------------------
# Strict value parsers (no loose coercion; empty strings map to SQL NULL)
# ---------------------------------------------------------------------------

def parse_required_text(raw: str | None, field_name: str) -> str:
    """Parse a required text value preserving exact non-empty content."""
    if raw is None or raw.strip() == "":
        raise IngestionValidationError(f"Missing required text value for '{field_name}'.")
    return raw


def parse_nullable_text(raw: str | None, _field_name: str) -> str | None:
    """Convert empty/whitespace-only CSV strings into SQL NULL."""
    if raw is None or raw.strip() == "":
        return None
    return raw


def parse_required_int(raw: str | None, field_name: str) -> int:
    """Parse a strict integer without accepting float strings."""
    if raw is None or raw.strip() == "":
        raise IngestionValidationError(f"Missing required integer for '{field_name}'.")
    cleaned = raw.strip()
    try:
        if "." in cleaned:
            raise ValueError("Decimal point not allowed in integer field")
        return int(cleaned)
    except ValueError as exc:
        raise IngestionValidationError(
            f"Invalid integer value '{raw}' for '{field_name}'."
        ) from exc


def parse_nullable_int(raw: str | None, field_name: str) -> int | None:
    """Parse an optional integer, returning None for empty CSV values."""
    if raw is None or raw.strip() == "":
        return None
    return parse_required_int(raw, field_name)


def parse_decimal(
    raw: str | None,
    field_name: str,
    *,
    nullable: bool = False,
    scale: str = "0.01",
) -> Decimal | None:
    """Parse a Decimal preserving exact fixed-point monetary/coordinate precision."""
    if raw is None or raw.strip() == "":
        if nullable:
            return None
        raise IngestionValidationError(f"Missing required decimal for '{field_name}'.")
    cleaned = raw.strip()
    try:
        return Decimal(cleaned).quantize(Decimal(scale))
    except (InvalidOperation, ValueError) as exc:
        raise IngestionValidationError(
            f"Invalid decimal value '{raw}' for '{field_name}'."
        ) from exc


def parse_bool(raw: str | None, field_name: str) -> bool:
    """Parse explicit boolean string ('true' or 'false', case-insensitive)."""
    if raw is None or raw.strip() == "":
        raise IngestionValidationError(f"Missing required boolean for '{field_name}'.")
    normalized = raw.strip().lower()
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    raise IngestionValidationError(f"Invalid boolean '{raw}' for '{field_name}'.")


def parse_nullable_date(raw: str | None, field_name: str) -> date | None:
    """Parse an optional ISO YYYY-MM-DD date string."""
    if raw is None or raw.strip() == "":
        return None
    cleaned = raw.strip()
    try:
        return date.fromisoformat(cleaned)
    except ValueError as exc:
        raise IngestionValidationError(
            f"Invalid ISO date '{raw}' for '{field_name}'."
        ) from exc


ParserFn = Callable[[str | None, str], Any]


@dataclass(frozen=True)
class TableSpec:
    """Ingestion metadata binding a CSV file to its SQLAlchemy model and parsers."""

    name: str
    filename: str
    model: type[Base]
    pk_field: str
    parsers: dict[str, ParserFn]
    unique_fields: tuple[str, ...] = ()
    db_enriched_columns: tuple[str, ...] = ()


TABLE_SPECS: tuple[TableSpec, ...] = (
    TableSpec(
        name="sources",
        filename="sources.csv",
        model=Source,
        pk_field="source_id",
        db_enriched_columns=("pricing_scope",),
        parsers={
            "source_id": parse_required_text,
            "source_name": parse_required_text,
            "original_url": parse_nullable_text,
            "collection_date": parse_nullable_date,
            "effective_date": parse_nullable_date,
            "source_type": parse_required_text,
        },
    ),
    TableSpec(
        name="hospitals",
        filename="hospitals.csv",
        model=Hospital,
        pk_field="hospital_id",
        unique_fields=("source_serial_no",),
        parsers={
            "hospital_id": parse_required_text,
            "source_serial_no": parse_required_int,
            "hospital_name": parse_required_text,
            "district": parse_required_text,
            "state": parse_required_text,
            "hospital_type": parse_required_text,
            "empanelment_type": parse_required_text,
            "hospital_contact": parse_required_text,
            "application_status": parse_required_text,
            "specialities_selected": parse_required_text,
            "current_specialities": parse_required_text,
            "upgraded_specialities": parse_nullable_text,
            "onboarded_convergence_scheme": parse_bool,
            "submitted_date": parse_nullable_date,
            "status_updated_date": parse_nullable_date,
            "source_id": parse_required_text,
        },
    ),
    TableSpec(
        name="doctors",
        filename="doctors.csv",
        model=Doctor,
        pk_field="doctor_id",
        unique_fields=("hp_id", "registration_number"),
        parsers={
            "doctor_id": parse_required_text,
            "hp_id": parse_required_text,
            "registration_number": parse_required_text,
            "doctor_name": parse_required_text,
            "doctor_category": parse_required_text,
            "registering_council": parse_required_text,
            "registration_year": parse_nullable_int,
            "source_note": parse_nullable_text,
            "source_id": parse_required_text,
        },
    ),
    TableSpec(
        name="medical_services",
        filename="medical_services.csv",
        model=MedicalService,
        pk_field="service_id",
        unique_fields=("service_name",),
        parsers={
            "service_id": parse_required_text,
            "service_type": parse_required_text,
            "category": parse_required_text,
            "service_name": parse_required_text,
            "patient_guide": parse_required_text,
            "source_id": parse_required_text,
        },
    ),
    TableSpec(
        name="facility_locations",
        filename="facility_locations.csv",
        model=FacilityLocation,
        pk_field="hospital_id",
        parsers={
            "hospital_id": parse_required_text,
            "address": parse_nullable_text,
            "locality": parse_nullable_text,
            "district": parse_required_text,
            "state": parse_required_text,
            "pin_code": parse_nullable_text,
            "latitude": lambda v, f: parse_decimal(v, f, nullable=True, scale="0.000001"),
            "longitude": lambda v, f: parse_decimal(v, f, nullable=True, scale="0.000001"),
            "source_id": parse_required_text,
        },
    ),
    TableSpec(
        name="diagnostic_prices",
        filename="diagnostic_prices.csv",
        model=DiagnosticPrice,
        pk_field="diagnostic_id",
        unique_fields=("service_id",),
        parsers={
            "diagnostic_id": parse_required_text,
            "service_id": parse_required_text,
            "price": lambda v, f: parse_decimal(v, f, nullable=True, scale="0.01"),
            "currency": parse_required_text,
            "price_type": parse_required_text,
            "is_price_missing": parse_bool,
            "remarks": parse_nullable_text,
            "effective_date": parse_nullable_date,
            "source_id": parse_required_text,
        },
    ),
    TableSpec(
        name="procedure_prices",
        filename="procedure_prices.csv",
        model=ProcedurePrice,
        pk_field="procedure_id",
        unique_fields=("cghs_sr_no",),
        parsers={
            "procedure_id": parse_required_text,
            "cghs_sr_no": parse_required_int,
            "procedure_name": parse_required_text,
            "section": parse_required_text,
            "non_nabh_rate": lambda v, f: parse_decimal(v, f, nullable=True, scale="0.01"),
            "nabh_rate": lambda v, f: parse_decimal(v, f, nullable=True, scale="0.01"),
            "currency": parse_required_text,
            "remarks": parse_nullable_text,
            "is_deleted_or_cross_ref": parse_bool,
            "reference_classification": parse_required_text,
            "source_id": parse_required_text,
        },
    ),
    TableSpec(
        name="medicine_prices",
        filename="medicine_prices.csv",
        model=MedicinePrice,
        pk_field="drug_code",
        unique_fields=("source_sr_no",),
        parsers={
            "drug_code": parse_required_int,
            "source_sr_no": parse_required_int,
            "generic_name": parse_required_text,
            "unit_size": parse_required_text,
            "mrp": lambda v, f: parse_decimal(v, f, nullable=False, scale="0.01"),
            "currency": parse_required_text,
            "is_zero_mrp": parse_bool,
            "price_classification": parse_required_text,
            "source_id": parse_required_text,
        },
    ),
    TableSpec(
        name="doctor_hospital_affiliations",
        filename="doctor_hospital_affiliations.csv",
        model=DoctorHospitalAffiliation,
        pk_field="affiliation_id",
        parsers={
            "affiliation_id": parse_required_text,
            "doctor_id": parse_required_text,
            "hospital_id": parse_required_text,
            "affiliation_source": parse_required_text,
            "verification_status": parse_required_text,
            "source_id": parse_required_text,
        },
    ),
    TableSpec(
        name="accreditations",
        filename="accreditations.csv",
        model=Accreditation,
        pk_field="accreditation_id",
        parsers={
            "accreditation_id": parse_required_text,
            "hospital_id": parse_required_text,
            "accreditation_type": parse_required_text,
            "accreditation_number": parse_nullable_text,
            "valid_from": parse_nullable_date,
            "valid_to": parse_nullable_date,
            "source_id": parse_required_text,
            "verification_status": parse_required_text,
        },
    ),
)

TABLE_SPECS_BY_NAME: dict[str, TableSpec] = {spec.name: spec for spec in TABLE_SPECS}


@dataclass
class ArchiveMemberInfo:
    """Metadata discovered for a single CSV inside the ZIP archive."""

    table_name: str
    filename: str
    archive_path: str
    file_size_bytes: int
    has_utf8_bom: bool
    headers: list[str]
    row_count: int


@dataclass
class PreIngestionResult:
    """Validated in-memory representation of all ten archive CSVs."""

    zip_path: Path
    members: dict[str, ArchiveMemberInfo]
    parsed_tables: dict[str, list[dict[str, Any]]]
    total_rows: int
    warnings: list[str] = field(default_factory=list)


def discover_archive_members(zip_path: Path) -> dict[str, str]:
    """Discover each required CSV in the ZIP by basename, verifying exactly one match."""
    if not zip_path.exists():
        raise IngestionValidationError(f"Dataset archive not found at '{zip_path}'.")

    with zipfile.ZipFile(zip_path, "r") as zf:
        file_entries = [info.filename for info in zf.infolist() if not info.is_dir()]

    by_basename: dict[str, list[str]] = {}
    for entry in file_entries:
        basename = entry.rsplit("/", 1)[-1]
        by_basename.setdefault(basename, []).append(entry)

    resolved: dict[str, str] = {}
    for spec in TABLE_SPECS:
        matches = by_basename.get(spec.filename, [])
        if len(matches) == 0:
            raise IngestionValidationError(
                f"Required CSV '{spec.filename}' was not found in '{zip_path}'."
            )
        if len(matches) > 1:
            raise IngestionValidationError(
                f"Expected exactly one '{spec.filename}' in '{zip_path}', found {matches}."
            )
        resolved[spec.name] = matches[0]
    return resolved


def validate_and_parse_archive(zip_path: Path | None = None) -> PreIngestionResult:
    """Read, validate, and strictly parse all ten CSVs from the dataset ZIP."""
    resolved_zip = zip_path if zip_path is not None else get_default_dataset_zip()
    resolved_paths = discover_archive_members(resolved_zip)
    members: dict[str, ArchiveMemberInfo] = {}
    parsed_tables: dict[str, list[dict[str, Any]]] = {}
    warnings: list[str] = []

    with zipfile.ZipFile(resolved_zip, "r") as zf:
        for spec in TABLE_SPECS:
            archive_path = resolved_paths[spec.name]
            zip_info = zf.getinfo(archive_path)
            raw_bytes = zf.read(archive_path)
            has_bom = raw_bytes.startswith(b"\xef\xbb\xbf")

            try:
                text_stream = io.StringIO(raw_bytes.decode("utf-8-sig"), newline="")
            except UnicodeDecodeError as exc:
                raise IngestionValidationError(
                    f"File '{archive_path}' is not valid UTF-8: {exc}"
                ) from exc

            reader = csv.reader(text_stream)
            try:
                headers = next(reader)
            except StopIteration as exc:
                raise IngestionValidationError(
                    f"CSV '{archive_path}' is missing a header row."
                ) from exc

            if len(headers) != len(set(headers)):
                raise IngestionValidationError(
                    f"CSV '{archive_path}' contains duplicate column names: {headers}"
                )

            model_columns = {
                col.name for col in Base.metadata.tables[spec.name].columns
            } - set(spec.db_enriched_columns)
            expected_columns = set(spec.parsers.keys())
            if set(headers) != model_columns or set(headers) != expected_columns:
                raise IngestionValidationError(
                    f"Header mismatch in '{spec.filename}': "
                    f"csv={headers}, model={sorted(model_columns)}"
                )

            parsed_rows: list[dict[str, Any]] = []
            seen_pks: set[Any] = set()
            seen_uniques: dict[str, set[Any]] = {u: set() for u in spec.unique_fields}

            for row_idx, raw_row in enumerate(reader, start=2):
                if len(raw_row) != len(headers):
                    raise IngestionValidationError(
                        f"Column count mismatch in '{spec.filename}' line {row_idx}: "
                        f"expected {len(headers)}, got {len(raw_row)}."
                    )
                raw_dict = dict(zip(headers, raw_row, strict=True))
                parsed_row: dict[str, Any] = {}
                for col_name in headers:
                    parsed_row[col_name] = spec.parsers[col_name](raw_dict[col_name], col_name)

                pk_val = parsed_row[spec.pk_field]
                if pk_val in seen_pks:
                    raise IngestionValidationError(
                        f"Duplicate primary key '{pk_val}' in '{spec.filename}' line {row_idx}."
                    )
                seen_pks.add(pk_val)

                for u_field in spec.unique_fields:
                    u_val = parsed_row[u_field]
                    if u_val is not None:
                        if u_val in seen_uniques[u_field]:
                            raise IngestionValidationError(
                                f"Duplicate unique value '{u_val}' for '{u_field}' "
                                f"in '{spec.filename}' line {row_idx}."
                            )
                        seen_uniques[u_field].add(u_val)

                parsed_rows.append(parsed_row)

            members[spec.name] = ArchiveMemberInfo(
                table_name=spec.name,
                filename=spec.filename,
                archive_path=archive_path,
                file_size_bytes=zip_info.file_size,
                has_utf8_bom=has_bom,
                headers=headers,
                row_count=len(parsed_rows),
            )
            parsed_tables[spec.name] = parsed_rows

    _validate_cross_table_integrity(parsed_tables, warnings)
    total_rows = sum(len(rows) for rows in parsed_tables.values())
    return PreIngestionResult(
        zip_path=resolved_zip,
        members=members,
        parsed_tables=parsed_tables,
        total_rows=total_rows,
        warnings=warnings,
    )


def _validate_cross_table_integrity(
    parsed_tables: dict[str, list[dict[str, Any]]],
    warnings: list[str],
) -> None:
    """Validate CSV-to-CSV foreign keys and domain flag invariants."""
    source_ids = {r["source_id"] for r in parsed_tables["sources"]}
    hospital_ids = {r["hospital_id"] for r in parsed_tables["hospitals"]}
    doctor_ids = {r["doctor_id"] for r in parsed_tables["doctors"]}
    service_ids = {r["service_id"] for r in parsed_tables["medical_services"]}

    # Validate source_id foreign keys across all tables
    for table_name, rows in parsed_tables.items():
        if table_name == "sources":
            continue
        for row in rows:
            if row["source_id"] not in source_ids:
                raise IngestionValidationError(
                    f"Orphan source_id '{row['source_id']}' in '{table_name}'."
                )

    # Validate facility_locations -> hospitals
    for row in parsed_tables["facility_locations"]:
        if row["hospital_id"] not in hospital_ids:
            raise IngestionValidationError(
                f"Orphan hospital_id '{row['hospital_id']}' in 'facility_locations'."
            )

    # Validate diagnostic_prices -> medical_services + missing price consistency
    for row in parsed_tables["diagnostic_prices"]:
        if row["service_id"] not in service_ids:
            raise IngestionValidationError(
                f"Orphan service_id '{row['service_id']}' in 'diagnostic_prices'."
            )
        if row["is_price_missing"] != (row["price"] is None):
            raise IngestionValidationError(
                f"Price-missing flag mismatch on '{row['diagnostic_id']}'."
            )

    # Validate procedure_prices deleted/cross-ref consistency
    for row in parsed_tables["procedure_prices"]:
        if row["is_deleted_or_cross_ref"] and (
            row["non_nabh_rate"] is not None or row["nabh_rate"] is not None
        ):
            raise IngestionValidationError(
                f"Deleted/cross-ref procedure '{row['procedure_id']}' has non-null rates."
            )

    # Validate medicine_prices zero-MRP consistency
    for row in parsed_tables["medicine_prices"]:
        expected_zero = row["mrp"] == Decimal("0.00")
        if row["is_zero_mrp"] != expected_zero:
            raise IngestionValidationError(
                f"Zero-MRP flag mismatch on drug_code={row['drug_code']}."
            )

    # Validate affiliations and accreditations (both empty and verified non-empty CSVs are valid)
    seen_aff_pairs: set[tuple[str, str]] = set()
    for row in parsed_tables["doctor_hospital_affiliations"]:
        if row["doctor_id"] not in doctor_ids or row["hospital_id"] not in hospital_ids:
            raise IngestionValidationError(
                f"Orphan FK in 'doctor_hospital_affiliations': {row['affiliation_id']}"
            )
        pair = (row["doctor_id"], row["hospital_id"])
        if pair in seen_aff_pairs:
            raise IngestionValidationError(
                f"Duplicate doctor-hospital affiliation pair {pair} in 'doctor_hospital_affiliations'."
            )
        seen_aff_pairs.add(pair)

    for row in parsed_tables["accreditations"]:
        if row["hospital_id"] not in hospital_ids:
            raise IngestionValidationError(
                f"Orphan hospital_id in 'accreditations': {row['accreditation_id']}"
            )
        if row["valid_from"] is not None and row["valid_to"] is not None and row["valid_to"] < row["valid_from"]:
            raise IngestionValidationError(
                f"Invalid accreditation date range on '{row['accreditation_id']}'."
            )


def build_pre_ingestion_summary(parsed: PreIngestionResult) -> dict[str, Any]:
    """Build a serializable pre-ingestion summary without secret values."""
    return {
        "archive_path": str(parsed.zip_path),
        "files_validated": len(parsed.members),
        "total_records": parsed.total_rows,
        "warnings": parsed.warnings,
        "tables": {
            name: {
                "filename": info.filename,
                "archive_path": info.archive_path,
                "file_size_bytes": info.file_size_bytes,
                "has_utf8_bom": info.has_utf8_bom,
                "column_count": len(info.headers),
                "columns": info.headers,
                "record_count": info.row_count,
            }
            for name, info in parsed.members.items()
        },
    }


def run_dry_run(zip_path: Path | None = None) -> dict[str, Any]:
    """Validate the ZIP archive and report intended inserts without touching the DB."""
    resolved_zip = zip_path if zip_path is not None else get_default_dataset_zip()
    parsed = validate_and_parse_archive(resolved_zip)
    return {
        "mode": "dry_run",
        "status": "validated",
        "database_modified": False,
        "pre_ingestion": build_pre_ingestion_summary(parsed),
        "intended_inserts": {name: len(rows) for name, rows in parsed.parsed_tables.items()},
        "intended_total_inserts": parsed.total_rows,
    }


def get_database_table_counts(session: Session) -> dict[str, int]:
    """Query current row counts for all ten tables using read-only COUNT(*)."""
    counts: dict[str, int] = {}
    for spec in TABLE_SPECS:
        pk_col = getattr(spec.model, spec.pk_field)
        count_val = session.execute(select(func.count(pk_col))).scalar_one()
        counts[spec.name] = int(count_val)
    return counts


def _normalize_db_value(val: Any) -> Any:
    """Normalize DB column values for exact row-level comparison with parsed CSV dicts."""
    if isinstance(val, Decimal):
        return val.normalize() if val == 0 else val
    return val


def reconcile_database(session: Session, parsed: PreIngestionResult) -> dict[str, Any]:
    """Perform row-level comparison and integrity queries against live PostgreSQL."""
    db_counts = get_database_table_counts(session)
    table_reconciliations: dict[str, dict[str, Any]] = {}
    all_reconciled = True

    for spec in TABLE_SPECS:
        expected_rows = parsed.parsed_tables[spec.name]
        pk_col = getattr(spec.model, spec.pk_field)
        db_objs = session.execute(select(spec.model).order_by(pk_col)).scalars().all()

        col_names = list(spec.parsers.keys())
        expected_by_pk = {
            row[spec.pk_field]: {k: _normalize_db_value(row[k]) for k in col_names}
            for row in expected_rows
        }
        actual_by_pk = {
            getattr(obj, spec.pk_field): {
                k: _normalize_db_value(getattr(obj, k)) for k in col_names
            }
            for obj in db_objs
        }

        missing_pks = sorted(set(expected_by_pk) - set(actual_by_pk), key=str)
        extra_pks = sorted(set(actual_by_pk) - set(expected_by_pk), key=str)
        mismatched_rows: list[dict[str, Any]] = []

        for pk in set(expected_by_pk) & set(actual_by_pk):
            exp = expected_by_pk[pk]
            act = actual_by_pk[pk]
            if exp != act:
                diff_fields = [k for k in col_names if exp[k] != act[k]]
                mismatched_rows.append({"pk": str(pk), "diff_fields": diff_fields})

        table_ok = (
            len(db_objs) == len(expected_rows)
            and not missing_pks
            and not extra_pks
            and not mismatched_rows
        )
        if not table_ok:
            all_reconciled = False

        table_reconciliations[spec.name] = {
            "csv_count": len(expected_rows),
            "db_count": len(db_objs),
            "missing_pk_count": len(missing_pks),
            "extra_pk_count": len(extra_pks),
            "mismatched_row_count": len(mismatched_rows),
            "sample_missing_pks": [str(x) for x in missing_pks[:5]],
            "sample_extra_pks": [str(x) for x in extra_pks[:5]],
            "sample_mismatches": mismatched_rows[:5],
            "reconciled": table_ok,
        }

    # Explicit SQL integrity & domain preservation queries
    fk_orphans = {
        "hospitals_source": int(
            session.execute(
                select(func.count(Hospital.hospital_id))
                .outerjoin(Source, Hospital.source_id == Source.source_id)
                .where(Source.source_id.is_(None))
            ).scalar_one()
        ),
        "facility_locations_hospital": int(
            session.execute(
                select(func.count(FacilityLocation.hospital_id))
                .outerjoin(Hospital, FacilityLocation.hospital_id == Hospital.hospital_id)
                .where(Hospital.hospital_id.is_(None))
            ).scalar_one()
        ),
        "doctors_source": int(
            session.execute(
                select(func.count(Doctor.doctor_id))
                .outerjoin(Source, Doctor.source_id == Source.source_id)
                .where(Source.source_id.is_(None))
            ).scalar_one()
        ),
        "medical_services_source": int(
            session.execute(
                select(func.count(MedicalService.service_id))
                .outerjoin(Source, MedicalService.source_id == Source.source_id)
                .where(Source.source_id.is_(None))
            ).scalar_one()
        ),
        "diagnostic_prices_service": int(
            session.execute(
                select(func.count(DiagnosticPrice.diagnostic_id))
                .outerjoin(MedicalService, DiagnosticPrice.service_id == MedicalService.service_id)
                .where(MedicalService.service_id.is_(None))
            ).scalar_one()
        ),
        "procedure_prices_source": int(
            session.execute(
                select(func.count(ProcedurePrice.procedure_id))
                .outerjoin(Source, ProcedurePrice.source_id == Source.source_id)
                .where(Source.source_id.is_(None))
            ).scalar_one()
        ),
        "medicine_prices_source": int(
            session.execute(
                select(func.count(MedicinePrice.drug_code))
                .outerjoin(Source, MedicinePrice.source_id == Source.source_id)
                .where(Source.source_id.is_(None))
            ).scalar_one()
        ),
    }

    null_preservation = {
        "diagnostic_missing_price_rows": int(
            session.execute(
                select(func.count(DiagnosticPrice.diagnostic_id)).where(
                    DiagnosticPrice.price.is_(None),
                    DiagnosticPrice.is_price_missing.is_(True),
                )
            ).scalar_one()
        ),
        "procedure_deleted_null_rate_rows": int(
            session.execute(
                select(func.count(ProcedurePrice.procedure_id)).where(
                    ProcedurePrice.is_deleted_or_cross_ref.is_(True),
                    ProcedurePrice.non_nabh_rate.is_(None),
                    ProcedurePrice.nabh_rate.is_(None),
                )
            ).scalar_one()
        ),
        "facility_locations_null_coords": int(
            session.execute(
                select(func.count(FacilityLocation.hospital_id)).where(
                    FacilityLocation.latitude.is_(None),
                    FacilityLocation.longitude.is_(None),
                    FacilityLocation.address.is_(None),
                    FacilityLocation.pin_code.is_(None),
                )
            ).scalar_one()
        ),
        "doctors_null_registration_year": int(
            session.execute(
                select(func.count(Doctor.doctor_id)).where(
                    Doctor.registration_year.is_(None)
                )
            ).scalar_one()
        ),
        "hospitals_null_dates": int(
            session.execute(
                select(func.count(Hospital.hospital_id)).where(
                    Hospital.submitted_date.is_(None),
                    Hospital.status_updated_date.is_(None),
                )
            ).scalar_one()
        ),
    }

    zero_mrp_count = int(
        session.execute(
            select(func.count(MedicinePrice.drug_code)).where(
                MedicinePrice.is_zero_mrp.is_(True),
                MedicinePrice.mrp == Decimal("0.00"),
            )
        ).scalar_one()
    )

    return {
        "is_reconciled": all_reconciled and all(v == 0 for v in fk_orphans.values()),
        "csv_total_records": parsed.total_rows,
        "db_total_records": sum(db_counts.values()),
        "db_counts": db_counts,
        "tables": table_reconciliations,
        "fk_orphans": fk_orphans,
        "null_preservation": null_preservation,
        "zero_mrp_flagged_count": zero_mrp_count,
        "empty_tables": {
            "doctor_hospital_affiliations": db_counts["doctor_hospital_affiliations"],
            "accreditations": db_counts["accreditations"],
        },
    }


def run_apply(
    session: Session,
    zip_path: Path | None = None,
    chunk_size: int = 500,
) -> dict[str, Any]:
    """Validate archive and atomically insert records if target tables are empty."""
    resolved_zip = zip_path if zip_path is not None else get_default_dataset_zip()
    parsed = validate_and_parse_archive(resolved_zip)
    existing_counts = get_database_table_counts(session)
    total_existing = sum(existing_counts.values())

    if total_existing > 0:
        reconciliation = reconcile_database(session, parsed)
        if reconciliation["is_reconciled"]:
            return {
                "mode": "apply",
                "status": "already_imported_reconciled",
                "database_modified": False,
                "inserted_counts": {spec.name: 0 for spec in TABLE_SPECS},
                "inserted_total": 0,
                "pre_ingestion": build_pre_ingestion_summary(parsed),
                "reconciliation": reconciliation,
            }
        raise PartialDatabaseStateError(
            "Target database already contains partial or mismatched records; aborting without modifications.",
            recovery_report={
                "mode": "apply",
                "status": "aborted_partial_or_mismatched",
                "database_modified": False,
                "existing_counts": existing_counts,
                "reconciliation": reconciliation,
            },
        )

    inserted_counts: dict[str, int] = {}
    try:
        for spec in TABLE_SPECS:
            rows = parsed.parsed_tables[spec.name]
            if not rows:
                inserted_counts[spec.name] = 0
                continue
            for start in range(0, len(rows), chunk_size):
                chunk = rows[start : start + chunk_size]
                session.execute(insert(spec.model), chunk)
            inserted_counts[spec.name] = len(rows)
        session.commit()
    except Exception:
        session.rollback()
        raise

    reconciliation = reconcile_database(session, parsed)
    if not reconciliation["is_reconciled"]:
        raise PartialDatabaseStateError(
            "Post-ingestion reconciliation detected a mismatch after commit.",
            recovery_report=reconciliation,
        )

    return {
        "mode": "apply",
        "status": "imported_and_reconciled",
        "database_modified": True,
        "inserted_counts": inserted_counts,
        "inserted_total": sum(inserted_counts.values()),
        "pre_ingestion": build_pre_ingestion_summary(parsed),
        "reconciliation": reconciliation,
    }
