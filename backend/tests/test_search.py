"""Phase 5 unit and integration tests for relevance search, pg_trgm query plans, and suggestions."""

from collections.abc import Generator
from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.dependencies import get_db
from app.main import app
from app.models import (
    DiagnosticPrice,
    Doctor,
    FacilityLocation,
    Hospital,
    MedicalService,
    MedicinePrice,
    ProcedurePrice,
    Source,
)
from app.services.search_engine import build_search_plan, normalize_search_query


@pytest.fixture()
def search_client() -> Generator[TestClient, None, None]:
    """Isolated SQLite fixture seeded with exact/prefix/substring/edge-case rows."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    with SessionLocal() as db:
        db.add_all(
            [
                Source(
                    source_id="SRC_HOSP_MP",
                    source_name="MP Hospitals Export",
                    original_url=None,
                    collection_date=date(2026, 12, 20),
                    effective_date=None,
                    source_type="government_registry",
                ),
                Source(
                    source_id="SRC_DOC_ABDM",
                    source_name="ABDM Professionals Registry",
                    original_url=None,
                    collection_date=None,
                    effective_date=None,
                    source_type="government_registry",
                ),
                Source(
                    source_id="SRC_DIAG_LIST",
                    source_name="Diagnostic Reference List",
                    original_url=None,
                    collection_date=None,
                    effective_date=None,
                    source_type="reference_tariff",
                ),
                Source(
                    source_id="SRC_CGHS_BPL",
                    source_name="CGHS Bhopal Rate List",
                    original_url=None,
                    collection_date=None,
                    effective_date=date(2024, 2, 1),
                    source_type="reference_tariff",
                ),
                Source(
                    source_id="SRC_PMBI_MRP",
                    source_name="PMBI MRP List",
                    original_url=None,
                    collection_date=None,
                    effective_date=None,
                    source_type="product_mrp_list",
                ),
            ]
        )
        db.flush()

        # Hospitals designed to verify Exact > Prefix > Substring > District-match ordering
        db.add_all(
            [
                Hospital(
                    hospital_id="H_SUBSTR",
                    source_serial_no=1,
                    hospital_name="NEW BHOPAL CARE HOSPITAL",
                    district="Indore",
                    state="MADHYA PRADESH",
                    hospital_type="Private(For Profit)",
                    empanelment_type="PMJAY",
                    hospital_contact="9000000001",
                    application_status="Hospital Approved for Empanelment",
                    specialities_selected="M1",
                    current_specialities="M1|S1",
                    upgraded_specialities=None,
                    onboarded_convergence_scheme=False,
                    submitted_date=None,
                    status_updated_date=None,
                    source_id="SRC_HOSP_MP",
                ),
                Hospital(
                    hospital_id="H_PREFIX",
                    source_serial_no=2,
                    hospital_name="BHOPAL MEMORIAL HOSPITAL",
                    district="Bhopal",
                    state="MADHYA PRADESH",
                    hospital_type="Public",
                    empanelment_type="PMJAY",
                    hospital_contact="9000000002",
                    application_status="Hospital Approved for Empanelment",
                    specialities_selected="M1",
                    current_specialities="M1|S16",
                    upgraded_specialities=None,
                    onboarded_convergence_scheme=False,
                    submitted_date=None,
                    status_updated_date=None,
                    source_id="SRC_HOSP_MP",
                ),
                Hospital(
                    hospital_id="H_EXACT",
                    source_serial_no=3,
                    hospital_name="Bhopal",
                    district="Bhopal",
                    state="MADHYA PRADESH",
                    hospital_type="Public",
                    empanelment_type="PMJAY",
                    hospital_contact="9000000003",
                    application_status="Hospital Approved for Empanelment",
                    specialities_selected="M1",
                    current_specialities="M1|S1",
                    upgraded_specialities=None,
                    onboarded_convergence_scheme=False,
                    submitted_date=None,
                    status_updated_date=None,
                    source_id="SRC_HOSP_MP",
                ),
                Hospital(
                    hospital_id="H_DIST_ONLY",
                    source_serial_no=4,
                    hospital_name="AIIMS CENTER",
                    district="Bhopal",
                    state="MADHYA PRADESH",
                    hospital_type="Public",
                    empanelment_type="Only CGHS",
                    hospital_contact="9000000004",
                    application_status="Hospital Approved for Empanelment",
                    specialities_selected="M1",
                    current_specialities="M1|ER",
                    upgraded_specialities=None,
                    onboarded_convergence_scheme=False,
                    submitted_date=None,
                    status_updated_date=None,
                    source_id="SRC_HOSP_MP",
                ),
            ]
        )
        db.flush()
        db.add_all(
            [
                FacilityLocation(
                    hospital_id=hid,
                    address=None,
                    locality=None,
                    district="Bhopal" if hid != "H_SUBSTR" else "Indore",
                    state="MADHYA PRADESH",
                    pin_code=None,
                    latitude=None,
                    longitude=None,
                    source_id="SRC_HOSP_MP",
                )
                for hid in ("H_SUBSTR", "H_PREFIX", "H_EXACT", "H_DIST_ONLY")
            ]
        )

        db.add_all(
            [
                Doctor(
                    doctor_id="71-0001",
                    hp_id="71-0001",
                    registration_number="MP-1001",
                    doctor_name="Zoya Khan",
                    doctor_category="Doctor (Allopathic)",
                    registering_council="Madhya Pradesh Medical Council",
                    registration_year=2022,
                    source_note=None,
                    source_id="SRC_DOC_ABDM",
                ),
                Doctor(
                    doctor_id="71-0002",
                    hp_id="71-0002",
                    registration_number="MPN-2002",
                    doctor_name="Zoya Nurse",
                    doctor_category="Nurse",
                    registering_council="Madhya Pradesh Nursing Registration Council",
                    registration_year=None,
                    source_note=None,
                    source_id="SRC_DOC_ABDM",
                ),
            ]
        )

        db.add_all(
            [
                MedicalService(
                    service_id="SVC_DIAG_0001",
                    service_type="Radiology",
                    category="CT Plain",
                    service_name="CT BRAIN PLAIN",
                    patient_guide="CT scan of the brain.",
                    source_id="SRC_DIAG_LIST",
                ),
                MedicalService(
                    service_id="SVC_DIAG_0042",
                    service_type="Laboratory",
                    category="Vitamins",
                    service_name="VITAMIN D",
                    patient_guide="Vitamin level assessment.",
                    source_id="SRC_DIAG_LIST",
                ),
            ]
        )
        db.flush()
        db.add_all(
            [
                DiagnosticPrice(
                    diagnostic_id="DIAG_0001",
                    service_id="SVC_DIAG_0001",
                    price=Decimal("1200.00"),
                    currency="INR",
                    price_type="reference_standard_rate",
                    is_price_missing=False,
                    remarks=None,
                    effective_date=None,
                    source_id="SRC_DIAG_LIST",
                ),
                DiagnosticPrice(
                    diagnostic_id="DIAG_0042",
                    service_id="SVC_DIAG_0042",
                    price=None,
                    currency="INR",
                    price_type="reference_standard_rate",
                    is_price_missing=True,
                    remarks="Charge not listed in source data",
                    effective_date=None,
                    source_id="SRC_DIAG_LIST",
                ),
            ]
        )

        db.add_all(
            [
                ProcedurePrice(
                    procedure_id="CGHS_1457",
                    cghs_sr_no=1457,
                    procedure_name="Serum Iron",
                    section="LABORATORY MEDICINE / BIO-CHEMISTRY",
                    non_nabh_rate=Decimal("81.00"),
                    nabh_rate=Decimal("93.00"),
                    currency="INR",
                    remarks=None,
                    is_deleted_or_cross_ref=False,
                    reference_classification="cghs_reference_rate",
                    source_id="SRC_CGHS_BPL",
                ),
                ProcedurePrice(
                    procedure_id="CGHS_1515",
                    cghs_sr_no=1515,
                    procedure_name="Serum Iron",
                    section="Nutritional Markers",
                    non_nabh_rate=Decimal("90.00"),
                    nabh_rate=Decimal("104.00"),
                    currency="INR",
                    remarks=None,
                    is_deleted_or_cross_ref=False,
                    reference_classification="cghs_reference_rate",
                    source_id="SRC_CGHS_BPL",
                ),
                ProcedurePrice(
                    procedure_id="CGHS_0384",
                    cghs_sr_no=384,
                    procedure_name="Serum Iron Deleted",
                    section="Biopsies",
                    non_nabh_rate=None,
                    nabh_rate=None,
                    currency="INR",
                    remarks="Deleted",
                    is_deleted_or_cross_ref=True,
                    reference_classification="cghs_reference_rate",
                    source_id="SRC_CGHS_BPL",
                ),
            ]
        )

        db.add_all(
            [
                MedicinePrice(
                    drug_code=1,
                    source_sr_no=1,
                    generic_name="Paracetamol Tablets IP 500 mg",
                    unit_size="10's",
                    mrp=Decimal("10.00"),
                    currency="INR",
                    is_zero_mrp=False,
                    price_classification="pmbi_reference_mrp",
                    source_id="SRC_PMBI_MRP",
                ),
                MedicinePrice(
                    drug_code=2,
                    source_sr_no=2,
                    generic_name="Aceclofenac 100mg and Paracetamol 325mg Tablets",
                    unit_size="10's",
                    mrp=Decimal("10.32"),
                    currency="INR",
                    is_zero_mrp=False,
                    price_classification="pmbi_reference_mrp",
                    source_id="SRC_PMBI_MRP",
                ),
                MedicinePrice(
                    drug_code=701,
                    source_sr_no=512,
                    generic_name="Pilocarpine Eye Drops IP 2% W/V",
                    unit_size="10 ml Vial",
                    mrp=Decimal("0.00"),
                    currency="INR",
                    is_zero_mrp=True,
                    price_classification="pmbi_reference_mrp",
                    source_id="SRC_PMBI_MRP",
                ),
            ]
        )
        db.commit()

    def override_get_db() -> Generator[Session, None, None]:
        with SessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_query_normalization_and_pg_trgm_plan_generation() -> None:
    """Verify whitespace normalization, short-query fuzzy guard, and Postgres pg_trgm SQL."""
    assert normalize_search_query(None) is None
    assert normalize_search_query("   \t\n  ") is None
    assert normalize_search_query("  serum   iron ") == "serum iron"

    mock_pg_session = MagicMock(spec=Session)
    mock_pg_session.get_bind.return_value.dialect = postgresql.dialect()

    # Short query (< 3 chars) must NOT emit pg_trgm fuzzy operators
    short_plan = build_search_plan(
        mock_pg_session,
        query="CT",
        primary_col=MedicalService.service_name,
    )
    assert short_plan.used_fuzzy is False
    short_sql = str(
        short_plan.where_clause.compile(dialect=postgresql.dialect())
    )
    assert "extensions.%" not in short_sql

    # Normal query (>= 3 chars) MUST emit pg_trgm operators and set LOCAL thresholds
    fuzzy_plan = build_search_plan(
        mock_pg_session,
        query="paracetaml",
        primary_col=MedicinePrice.generic_name,
        secondary_cols=(MedicinePrice.unit_size,),
    )
    assert fuzzy_plan.used_fuzzy is True
    cfg = get_settings()
    assert cfg.search_min_fuzzy_query_length == 3
    assert cfg.search_similarity_threshold == 0.30
    assert cfg.search_word_similarity_threshold == 0.48
    fuzzy_sql = str(
        fuzzy_plan.where_clause.compile(dialect=postgresql.dialect())
    )
    assert "OPERATOR(extensions.%%)" in fuzzy_sql
    assert "OPERATOR(extensions.%%>)" in fuzzy_sql
    assert mock_pg_session.execute.call_count == 2

    # Custom centralized settings override disables fuzzy matching for 4-char query when min=5
    strict_settings = Settings(_env_file=None, search_min_fuzzy_query_length=5)
    overridden_plan = build_search_plan(
        mock_pg_session,
        query="test",
        primary_col=MedicalService.service_name,
        settings=strict_settings,
    )
    assert overridden_plan.used_fuzzy is False


def test_relevance_ranking_exact_prefix_substring_and_secondary(
    search_client: TestClient,
) -> None:
    """Verify Exact > Prefix > Primary Substring > Secondary Exact ordering."""
    resp = search_client.get("/api/v1/facilities", params={"q": "bhopal"})
    assert resp.status_code == 200
    ids = [item["hospital_id"] for item in resp.json()["items"]]
    assert ids == ["H_EXACT", "H_PREFIX", "H_SUBSTR", "H_DIST_ONLY"]

    # Case-insensitive equivalence
    resp_upper = search_client.get("/api/v1/facilities", params={"q": "BHOPAL"})
    assert [item["hospital_id"] for item in resp_upper.json()["items"]] == ids


def test_empty_whitespace_short_no_result_and_special_char_queries(
    search_client: TestClient,
) -> None:
    """Verify safe handling of empty, whitespace, short, unmatched, and SQLi-like inputs."""
    all_resp = search_client.get("/api/v1/facilities")
    empty_resp = search_client.get("/api/v1/facilities", params={"q": ""})
    ws_resp = search_client.get("/api/v1/facilities", params={"q": "    "})
    assert empty_resp.json()["items"] == all_resp.json()["items"]
    assert ws_resp.json()["items"] == all_resp.json()["items"]

    # Short 2-char query uses exact/prefix/substring safely
    short_resp = search_client.get("/api/v1/services", params={"q": "CT"})
    assert short_resp.status_code == 200
    assert short_resp.json()["items"][0]["service_id"] == "SVC_DIAG_0001"

    # Unmatched query
    none_resp = search_client.get("/api/v1/medicines", params={"q": "zzzz_nonexistent_999"})
    assert none_resp.status_code == 200
    assert none_resp.json()["items"] == []
    assert none_resp.json()["pagination"]["total_items"] == 0

    # SQL-injection-like & wildcard inputs must not crash or match everything
    for payload in ("' OR '1'='1'; DROP TABLE hospitals; --", "%_\\"):
        inj_resp = search_client.get("/api/v1/facilities", params={"q": payload})
        assert inj_resp.status_code == 200
        assert inj_resp.json()["items"] == []


def test_domain_filters_and_integrity_preserved_under_search(
    search_client: TestClient,
) -> None:
    """Verify filters, NULL prices, duplicate procedures, zero-MRP, and categories under q."""
    # Facilities: q + district + exact specialty token S1
    fac = search_client.get(
        "/api/v1/facilities",
        params={"q": "bhopal", "district": "Bhopal", "specialty_code": ["S1"]},
    )
    assert fac.status_code == 200
    assert [i["hospital_id"] for i in fac.json()["items"]] == ["H_EXACT"]

    # Professionals: council search + category filter + no false hospital links
    prof = search_client.get(
        "/api/v1/professionals",
        params={"q": "Nursing", "category": "Nurse"},
    )
    assert prof.status_code == 200
    assert len(prof.json()["items"]) == 1
    assert prof.json()["items"][0]["doctor_category"] == "Nurse"
    assert prof.json()["items"][0]["affiliations_available"] is False

    # Diagnostic prices: VITAMIN D remains NULL price
    diag = search_client.get("/api/v1/diagnostic-prices", params={"q": "Vitamin"})
    assert diag.status_code == 200
    assert diag.json()["items"][0]["diagnostic_id"] == "DIAG_0042"
    assert diag.json()["items"][0]["price"] is None

    # Procedures: deleted excluded by default, duplicate Serum Iron preserved
    proc = search_client.get("/api/v1/procedure-prices", params={"q": "Serum Iron"})
    assert proc.status_code == 200
    assert [i["procedure_id"] for i in proc.json()["items"]] == ["CGHS_1457", "CGHS_1515"]

    # Medicines: prefix beats substring; zero-MRP retains warning
    med = search_client.get("/api/v1/medicines", params={"q": "Paracetamol"})
    assert med.status_code == 200
    assert [i["drug_code"] for i in med.json()["items"]] == [1, 2]

    zero_med = search_client.get("/api/v1/medicines", params={"q": "10 ml Vial"})
    assert zero_med.status_code == 200
    assert zero_med.json()["items"][0]["drug_code"] == 701
    assert zero_med.json()["items"][0]["is_zero_mrp"] is True
    assert "does not mean the medicine is free" in zero_med.json()["items"][0]["mrp_notice"]

    # Sources search preserves original_url=None
    src = search_client.get("/api/v1/sources", params={"q": "CGHS"})
    assert src.status_code == 200
    assert src.json()["total_sources"] == 1
    assert src.json()["items"][0]["source_id"] == "SRC_CGHS_BPL"
    assert src.json()["items"][0]["original_url"] is None


def test_search_suggestions_endpoint_behavior(search_client: TestClient) -> None:
    """Verify /api/v1/search/suggestions database backing, limits, entity filters, and empty states."""
    # Empty / 1-char / unmatched return valid empty payloads
    for bad_q in ("", "   ", "a", "zzzz_unmatched"):
        r = search_client.get("/api/v1/search/suggestions", params={"q": bad_q})
        assert r.status_code == 200
        assert r.json()["items"] == []
        assert r.json()["total"] == 0

    # Cross-entity match
    r_all = search_client.get("/api/v1/search/suggestions", params={"q": "bhopal", "limit": 3})
    assert r_all.status_code == 200
    data = r_all.json()
    assert data["total"] <= 3
    assert data["items"][0]["entity_type"] == "facility"
    assert data["items"][0]["entity_id"] == "H_EXACT"
    assert data["items"][0]["match_type"] == "exact"

    # Entity filter
    r_med = search_client.get(
        "/api/v1/search/suggestions",
        params={"q": "Paracetamol", "entity_type": ["medicine"]},
    )
    assert r_med.status_code == 200
    assert all(i["entity_type"] == "medicine" for i in r_med.json()["items"])
    assert [i["entity_id"] for i in r_med.json()["items"]] == ["1", "2"]

    # Duplicate procedure names with distinct IDs are not collapsed
    r_proc = search_client.get(
        "/api/v1/search/suggestions",
        params={"q": "Serum Iron", "entity_type": ["procedure"]},
    )
    assert r_proc.status_code == 200
    assert {i["entity_id"] for i in r_proc.json()["items"]} == {"CGHS_1457", "CGHS_1515"}

    # Limit bounds enforcement
    r_bad_limit = search_client.get(
        "/api/v1/search/suggestions",
        params={"q": "bhopal", "limit": 26},
    )
    assert r_bad_limit.status_code == 422
    assert r_bad_limit.json()["error"]["code"] == "VALIDATION_ERROR"
