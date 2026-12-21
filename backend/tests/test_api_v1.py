"""Phase 4 unit and contract tests for all /api/v1 healthcare read endpoints."""

from collections.abc import Generator
from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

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


@pytest.fixture()
def seeded_client() -> Generator[TestClient, None, None]:
    """Provide a TestClient backed by an isolated in-memory SQLite fixture."""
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
                    source_name="ABDM Registry",
                    original_url=None,
                    collection_date=None,
                    effective_date=None,
                    source_type="government_registry",
                ),
                Source(
                    source_id="SRC_DIAG_LIST",
                    source_name="Diagnostic Standard List",
                    original_url=None,
                    collection_date=None,
                    effective_date=None,
                    source_type="reference_tariff",
                    pricing_scope="Reference Standard Rate — Not hospital-specific",
                ),
                Source(
                    source_id="SRC_CGHS_BPL",
                    source_name="CGHS Bhopal Rate List",
                    original_url=None,
                    collection_date=None,
                    effective_date=date(2024, 2, 1),
                    source_type="reference_tariff",
                    pricing_scope="CGHS Bhopal Reference Rate — Not hospital-specific",
                ),
                Source(
                    source_id="SRC_PMBI_MRP",
                    source_name="PMBI MRP List",
                    original_url=None,
                    collection_date=None,
                    effective_date=None,
                    source_type="product_mrp_list",
                    pricing_scope="PMBI Reference MRP (per source unit_size) — Not guaranteed pharmacy selling price",
                ),
            ]
        )
        db.flush()

        db.add_all(
            [
                Hospital(
                    hospital_id="HOSP_BPL_1",
                    source_serial_no=1,
                    hospital_name="JP DISTRICT HOSPITAL BHOPAL",
                    district="Bhopal",
                    state="MADHYA PRADESH",
                    hospital_type="Public",
                    empanelment_type="PMJAY",
                    hospital_contact="7552556812",
                    application_status="Hospital Approved for Empanelment",
                    specialities_selected="M1|S1|S4",
                    current_specialities="M1|S1|S4|SO",
                    upgraded_specialities="SO",
                    onboarded_convergence_scheme=False,
                    submitted_date=None,
                    status_updated_date=None,
                    source_id="SRC_HOSP_MP",
                ),
                Hospital(
                    hospital_id="HOSP_IND_2",
                    source_serial_no=2,
                    hospital_name="CARE SPECIALTY CLINIC INDORE",
                    district="Indore",
                    state="MADHYA PRADESH",
                    hospital_type="Private(For Profit)",
                    empanelment_type="Only CGHS",
                    hospital_contact="7314001234",
                    application_status="Hospital Approved for Empanelment",
                    specialities_selected="M1|S16",
                    current_specialities="M1|S16",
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
                    hospital_id="HOSP_BPL_1",
                    address=None,
                    locality=None,
                    district="Bhopal",
                    state="MADHYA PRADESH",
                    pin_code=None,
                    latitude=None,
                    longitude=None,
                    source_id="SRC_HOSP_MP",
                ),
                FacilityLocation(
                    hospital_id="HOSP_IND_2",
                    address=None,
                    locality=None,
                    district="Indore",
                    state="MADHYA PRADESH",
                    pin_code=None,
                    latitude=None,
                    longitude=None,
                    source_id="SRC_HOSP_MP",
                ),
            ]
        )

        db.add_all(
            [
                Doctor(
                    doctor_id="71-0001-0001-0001",
                    hp_id="71-0001-0001-0001",
                    registration_number="MP-10001",
                    doctor_name="Dr. Asha Verma",
                    doctor_category="Doctor (Allopathic)",
                    registering_council="Madhya Pradesh Medical Council",
                    registration_year=2020,
                    source_note=None,
                    source_id="SRC_DOC_ABDM",
                ),
                Doctor(
                    doctor_id="71-0002-0002-0002",
                    hp_id="71-0002-0002-0002",
                    registration_number="MPN-20002",
                    doctor_name="Ramesh Tiwari",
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
                    service_type="Laboratory",
                    category="Glucose & Diabetes",
                    service_name="BLOOD SUGAR FBS,PPBS,RBS",
                    patient_guide="Glucose control biochemical testing.",
                    source_id="SRC_DIAG_LIST",
                ),
                MedicalService(
                    service_id="SVC_DIAG_0042",
                    service_type="Laboratory",
                    category="Vitamins",
                    service_name="VITAMIN D (25-OH)",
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
                    price=Decimal("50.00"),
                    currency="INR",
                    price_type="reference_standard_rate",
                    is_price_missing=False,
                    remarks="Per test (each)",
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
                    procedure_id="CGHS_0001",
                    cghs_sr_no=1,
                    procedure_name="Consultation OPD",
                    section="General",
                    non_nabh_rate=Decimal("350.00"),
                    nabh_rate=Decimal("350.00"),
                    currency="INR",
                    remarks=None,
                    is_deleted_or_cross_ref=False,
                    reference_classification="cghs_reference_rate",
                    source_id="SRC_CGHS_BPL",
                ),
                ProcedurePrice(
                    procedure_id="CGHS_0384",
                    cghs_sr_no=384,
                    procedure_name="Muscle Biopsy (See CGHS rate code 1724)",
                    section="Biopsies",
                    non_nabh_rate=None,
                    nabh_rate=None,
                    currency="INR",
                    remarks="See code 1724",
                    is_deleted_or_cross_ref=True,
                    reference_classification="cghs_reference_rate",
                    source_id="SRC_CGHS_BPL",
                ),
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
            ]
        )

        db.add_all(
            [
                MedicinePrice(
                    drug_code=1,
                    source_sr_no=1,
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


def test_facilities_list_filters_pagination_and_null_location(
    seeded_client: TestClient,
) -> None:
    """Verify facility discovery filters, exact specialty token match, and NULL geo fields."""
    resp = seeded_client.get("/api/v1/facilities", params={"page": 1, "page_size": 1})
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["items"]) == 1
    assert body["pagination"] == {
        "page": 1,
        "page_size": 1,
        "total_items": 2,
        "total_pages": 2,
        "has_next": True,
        "has_prev": False,
    }
    assert body["meta"]["source_ids"] == ["SRC_HOSP_MP"]

    # Specialty S1 must not match S16
    s1_resp = seeded_client.get("/api/v1/facilities", params={"specialty_code": ["S1"]})
    assert s1_resp.status_code == 200
    s1_items = s1_resp.json()["items"]
    assert len(s1_items) == 1
    assert s1_items[0]["hospital_id"] == "HOSP_BPL_1"
    assert s1_items[0]["location"] == {
        "address": None,
        "locality": None,
        "district": "Bhopal",
        "state": "MADHYA PRADESH",
        "pin_code": None,
        "latitude": None,
        "longitude": None,
        "has_coordinates": False,
    }

    # District + upgrades filter + empty search result
    empty_resp = seeded_client.get("/api/v1/facilities", params={"district": "NoSuchDistrict"})
    assert empty_resp.status_code == 200
    assert empty_resp.json()["items"] == []
    assert empty_resp.json()["pagination"]["total_items"] == 0
    assert empty_resp.json()["pagination"]["total_pages"] == 0


def test_facilities_facets_detail_and_invalid_sort_and_404(
    seeded_client: TestClient,
) -> None:
    """Verify facility facets, detail empty flags, invalid sort_by (422), and 404."""
    facets = seeded_client.get("/api/v1/facilities/facets")
    assert facets.status_code == 200
    assert facets.json() == {
        "districts": ["Bhopal", "Indore"],
        "states": ["MADHYA PRADESH"],
        "hospital_types": ["Private(For Profit)", "Public"],
        "empanelment_types": ["Only CGHS", "PMJAY"],
        "specialty_codes": ["M1", "S1", "S16", "S4", "SO"],
    }

    detail = seeded_client.get("/api/v1/facilities/HOSP_BPL_1")
    assert detail.status_code == 200
    d_body = detail.json()
    assert d_body["accreditations"] == []
    assert d_body["accreditations_available"] is False
    assert d_body["linked_professionals"] == []
    assert d_body["affiliations_available"] is False
    assert d_body["source"]["source_id"] == "SRC_HOSP_MP"

    bad_sort = seeded_client.get("/api/v1/facilities", params={"sort_by": "invalid_col"})
    assert bad_sort.status_code == 422
    assert bad_sort.json()["error"]["code"] == "VALIDATION_ERROR"

    not_found = seeded_client.get("/api/v1/facilities/HOSP_MISSING")
    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "RESOURCE_NOT_FOUND"


def test_professionals_search_filters_and_no_false_links(
    seeded_client: TestClient,
) -> None:
    """Verify professionals search by name/reg_no, category, null year, and empty affiliations."""
    resp = seeded_client.get("/api/v1/professionals", params={"category": "Nurse"})
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["doctor_name"] == "Ramesh Tiwari"
    assert body["items"][0]["registration_year"] is None
    assert body["items"][0]["hospital_affiliations"] == []
    assert body["items"][0]["affiliations_available"] is False
    assert "not linked to hospitals" in body["meta"]["notice"]

    by_reg = seeded_client.get("/api/v1/professionals", params={"q": "MP-10001"})
    assert by_reg.status_code == 200
    assert by_reg.json()["items"][0]["doctor_id"] == "71-0001-0001-0001"

    bad_range = seeded_client.get(
        "/api/v1/professionals",
        params={"registration_year_min": 2022, "registration_year_max": 2018},
    )
    assert bad_range.status_code == 400
    assert bad_range.json()["error"]["code"] == "BAD_REQUEST"

    detail = seeded_client.get("/api/v1/professionals/71-0001-0001-0001")
    assert detail.status_code == 200
    assert detail.json()["affiliations_available"] is False


def test_services_and_diagnostic_prices_preserve_null_prices(
    seeded_client: TestClient,
) -> None:
    """Verify services + diagnostic prices keep DIAG_0042 price NULL and exclude_missing_price works."""
    svc_resp = seeded_client.get("/api/v1/services", params={"service_type": "Laboratory"})
    assert svc_resp.status_code == 200
    assert svc_resp.json()["pagination"]["total_items"] == 2

    svc_detail = seeded_client.get("/api/v1/services/SVC_DIAG_0042")
    assert svc_detail.status_code == 200
    assert svc_detail.json()["diagnostic_price"]["price"] is None
    assert svc_detail.json()["diagnostic_price"]["is_price_missing"] is True
    assert svc_detail.json()["diagnostic_price"]["price_status"] == "not_listed"

    diag_all = seeded_client.get("/api/v1/diagnostic-prices")
    assert diag_all.status_code == 200
    assert diag_all.json()["pagination"]["total_items"] == 2

    diag_filtered = seeded_client.get(
        "/api/v1/diagnostic-prices",
        params={"exclude_missing_price": True},
    )
    assert diag_filtered.status_code == 200
    assert diag_filtered.json()["pagination"]["total_items"] == 1
    assert diag_filtered.json()["items"][0]["diagnostic_id"] == "DIAG_0001"

    diag_detail = seeded_client.get("/api/v1/diagnostic-prices/DIAG_0042")
    assert diag_detail.status_code == 200
    assert diag_detail.json()["price"] is None
    assert diag_detail.json()["is_price_missing"] is True


def test_procedure_prices_deleted_filter_and_duplicate_names(
    seeded_client: TestClient,
) -> None:
    """Verify deleted CGHS rows excluded by default, duplicate Serum Iron kept, and scope label."""
    default_resp = seeded_client.get("/api/v1/procedure-prices")
    assert default_resp.status_code == 200
    assert default_resp.json()["pagination"]["total_items"] == 3
    assert (
        default_resp.json()["items"][0]["tariff_scope"]
        == "CGHS Bhopal Reference Rate — Not hospital-specific"
    )
    assert default_resp.json()["items"][0]["pricing_scope_status"] == "verified"

    with_deleted = seeded_client.get(
        "/api/v1/procedure-prices",
        params={"include_deleted": True},
    )
    assert with_deleted.status_code == 200
    assert with_deleted.json()["pagination"]["total_items"] == 4

    serum_resp = seeded_client.get("/api/v1/procedure-prices", params={"q": "Serum Iron"})
    assert serum_resp.status_code == 200
    assert len(serum_resp.json()["items"]) == 2

    deleted_detail = seeded_client.get("/api/v1/procedure-prices/CGHS_0384")
    assert deleted_detail.status_code == 200
    assert deleted_detail.json()["is_deleted_or_cross_ref"] is True
    assert deleted_detail.json()["non_nabh_rate"] is None
    assert deleted_detail.json()["nabh_rate"] is None


def test_medicines_zero_mrp_preservation_and_notice(
    seeded_client: TestClient,
) -> None:
    """Verify zero-MRP flag, non-free notice, and exclude_zero_mrp filter."""
    resp = seeded_client.get("/api/v1/medicines")
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == 2

    zero_item = next(i for i in items if i["drug_code"] == 701)
    assert zero_item["is_zero_mrp"] is True
    assert zero_item["mrp"] == 0.0
    assert zero_item["mrp_status"] == "not_published_zero_mrp"
    assert (
        zero_item["mrp_notice"]
        == "MRP not published in source; does not mean the medicine is free."
    )

    excl_resp = seeded_client.get("/api/v1/medicines", params={"exclude_zero_mrp": True})
    assert excl_resp.status_code == 200
    assert excl_resp.json()["pagination"]["total_items"] == 1
    assert excl_resp.json()["items"][0]["drug_code"] == 1

    med_detail = seeded_client.get("/api/v1/medicines/701")
    assert med_detail.status_code == 200
    assert med_detail.json()["source"]["source_id"] == "SRC_PMBI_MRP"
    assert (
        med_detail.json()["pricing_scope"]
        == "PMBI Reference MRP (per source unit_size) — Not guaranteed pharmacy selling price"
    )
    assert med_detail.json()["pricing_scope_status"] == "verified"


def test_sources_and_dynamic_metadata_summary(seeded_client: TestClient) -> None:
    """Verify source provenance counts and dynamic /api/v1/meta/summary calculations."""
    sources_resp = seeded_client.get("/api/v1/sources")
    assert sources_resp.status_code == 200
    s_body = sources_resp.json()
    assert s_body["total_sources"] == 5
    hosp_src = next(i for i in s_body["items"] if i["source_id"] == "SRC_HOSP_MP")
    assert hosp_src["original_url"] is None
    assert hosp_src["record_count"] == 4
    assert hosp_src["table_counts"] == {"hospitals": 2, "facility_locations": 2}

    single_src = seeded_client.get("/api/v1/sources/SRC_CGHS_BPL")
    assert single_src.status_code == 200
    assert single_src.json()["record_count"] == 4

    missing_src = seeded_client.get("/api/v1/sources/SRC_NONE")
    assert missing_src.status_code == 404
    assert missing_src.json()["error"]["code"] == "RESOURCE_NOT_FOUND"

    meta_resp = seeded_client.get("/api/v1/meta/summary")
    assert meta_resp.status_code == 200
    assert meta_resp.json() == {
        "counts": {
            "hospitals": 2,
            "professionals": 2,
            "medical_services": 2,
            "diagnostic_prices": 2,
            "procedure_prices": 4,
            "active_procedure_prices": 3,
            "medicine_prices": 2,
            "priced_medicines": 1,
            "zero_mrp_medicines": 1,
            "affiliations": 0,
            "accreditations": 0,
            "sources": 5,
        },
        "coverage": {
            "hospital_states": ["MADHYA PRADESH"],
            "hospital_districts_count": 2,
            "facilities_with_coordinates": 0,
            "affiliations_available": False,
            "accreditations_available": False,
        },
    }


def test_pagination_bounds_validation(seeded_client: TestClient) -> None:
    """Verify FastAPI rejects page < 1 and page_size > 100 with 422."""
    r1 = seeded_client.get("/api/v1/facilities", params={"page": 0})
    assert r1.status_code == 422
    assert r1.json()["error"]["code"] == "VALIDATION_ERROR"

    r2 = seeded_client.get("/api/v1/medicines", params={"page_size": 101})
    assert r2.status_code == 422
    assert r2.json()["error"]["code"] == "VALIDATION_ERROR"


def test_unknown_pricing_scope_not_invented_for_unverified_source() -> None:
    """Verify sources with NULL pricing_scope return explicit unknown_unavailable status."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    with SessionLocal() as db:
        db.add(
            Source(
                source_id="SRC_CUSTOM_UNVERIFIED",
                source_name="Unverified Regional List",
                original_url=None,
                collection_date=None,
                effective_date=None,
                source_type="reference_tariff",
                pricing_scope=None,
            )
        )
        db.flush()
        db.add(
            ProcedurePrice(
                procedure_id="CUST_0001",
                cghs_sr_no=1,
                procedure_name="Custom Procedure",
                section="General",
                non_nabh_rate=Decimal("100.00"),
                nabh_rate=None,
                currency="USD",
                remarks=None,
                is_deleted_or_cross_ref=False,
                reference_classification="regional_tariff",
                source_id="SRC_CUSTOM_UNVERIFIED",
            )
        )
        db.commit()

    def override_get_db() -> Generator[Session, None, None]:
        with SessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            resp = client.get("/api/v1/procedure-prices/CUST_0001")
        assert resp.status_code == 200
        body = resp.json()
        assert body["currency"] == "USD"
        assert body["tariff_scope"] is None
        assert body["pricing_scope_status"] == "unknown_unavailable"
        assert body["source"]["pricing_scope"] is None
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
