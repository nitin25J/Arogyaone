"""Phase 6 tests for reference-based healthcare cost estimation."""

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
    MedicalService,
    MedicinePrice,
    ProcedurePrice,
    Source,
)


@pytest.fixture()
def estimate_client() -> Generator[TestClient, None, None]:
    """Isolated SQLite fixture with full diagnostic, procedure, and medicine edge cases."""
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
                    source_id="SRC_DIAG_LIST",
                    source_name="Diagnostic Standard Price List",
                    original_url=None,
                    collection_date=None,
                    effective_date=None,
                    source_type="reference_tariff",
                    pricing_scope="Reference Standard Rate — Not hospital-specific",
                ),
                Source(
                    source_id="SRC_CGHS_BPL",
                    source_name="CGHS Package Rate List, Bhopal",
                    original_url=None,
                    collection_date=None,
                    effective_date=date(2024, 2, 1),
                    source_type="reference_tariff",
                    pricing_scope="CGHS Bhopal Reference Rate — Not hospital-specific",
                ),
                Source(
                    source_id="SRC_PMBI_MRP",
                    source_name="PMBI Product List PDF",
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
                MedicalService(
                    service_id="SVC_DIAG_0001",
                    service_type="Laboratory",
                    category="Glucose & Diabetes",
                    service_name="BLOOD SUGAR FBS,PPBS,RBS",
                    patient_guide="Glucose test.",
                    source_id="SRC_DIAG_LIST",
                ),
                MedicalService(
                    service_id="SVC_DIAG_0002",
                    service_type="Laboratory",
                    category="Glucose & Diabetes",
                    service_name="DIABETIC PROFILE",
                    patient_guide="Diabetic profile.",
                    source_id="SRC_DIAG_LIST",
                ),
                MedicalService(
                    service_id="SVC_DIAG_0042",
                    service_type="Laboratory",
                    category="Vitamins",
                    service_name="VITAMIN D",
                    patient_guide="Vitamin D.",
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
                    diagnostic_id="DIAG_0002",
                    service_id="SVC_DIAG_0002",
                    price=Decimal("1000.00"),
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
                    procedure_id="CGHS_0003",
                    cghs_sr_no=3,
                    procedure_name="Dressings of wounds",
                    section="General",
                    non_nabh_rate=Decimal("255.00"),
                    nabh_rate=Decimal("300.00"),
                    currency="INR",
                    remarks="w.e.f. 1.02.2024",
                    is_deleted_or_cross_ref=False,
                    reference_classification="cghs_reference_rate",
                    source_id="SRC_CGHS_BPL",
                ),
                ProcedurePrice(
                    procedure_id="CGHS_NULL_RATE",
                    cghs_sr_no=9998,
                    procedure_name="Synthetic Unrated Procedure",
                    section="General",
                    non_nabh_rate=None,
                    nabh_rate=None,
                    currency="INR",
                    remarks="Pending rate",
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
                    drug_code=2,
                    source_sr_no=2,
                    generic_name="Rounding Precision Drug",
                    unit_size="10's",
                    mrp=Decimal("10.33"),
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


def test_diagnostics_valid_multiple_and_missing_price(estimate_client: TestClient) -> None:
    """Verify valid multi-diagnostic math and NULL preservation for DIAG_0042."""
    resp = estimate_client.post(
        "/api/v1/cost-estimates",
        json={
            "items": [
                {"item_type": "diagnostic", "item_id": "DIAG_0001", "quantity": 2},
                {"item_type": "diagnostic", "item_id": "DIAG_0002", "quantity": 1},
                {"item_type": "diagnostic", "item_id": "DIAG_0042", "quantity": 1},
            ]
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["patient_payable_total"] is None
    assert body["subtotals"]["diagnostics_reference_total"] == 1100.0
    assert body["subtotals"]["diagnostics_calculable_count"] == 2
    assert body["subtotals"]["diagnostics_unavailable_count"] == 1

    missing_line = body["items"][2]
    assert missing_line["item_id"] == "DIAG_0042"
    assert missing_line["source_unit_price"] is None
    assert missing_line["line_total"] is None
    assert missing_line["availability_status"] == "missing_price"


def test_procedures_non_nabh_nabh_both_missing_and_deleted(
    estimate_client: TestClient,
) -> None:
    """Verify CGHS NABH/non-NABH separation, both scenario, unrated, and deleted exclusion."""
    # Non-NABH only
    r_non = estimate_client.post(
        "/api/v1/cost-estimates",
        json={
            "items": [
                {
                    "item_type": "procedure",
                    "item_id": "CGHS_0003",
                    "quantity": 2,
                    "procedure_rate_basis": "non_nabh",
                }
            ]
        },
    )
    assert r_non.status_code == 200
    b_non = r_non.json()
    assert b_non["subtotals"]["procedures_non_nabh_reference_total"] == 510.0
    assert b_non["subtotals"]["procedures_nabh_reference_total"] is None
    assert b_non["items"][0]["non_nabh_line_total"] == 510.0
    assert b_non["items"][0]["nabh_line_total"] is None

    # NABH only
    r_nabh = estimate_client.post(
        "/api/v1/cost-estimates",
        json={
            "items": [
                {
                    "item_type": "procedure",
                    "item_id": "CGHS_0003",
                    "quantity": 1,
                    "procedure_rate_basis": "nabh",
                }
            ]
        },
    )
    assert r_nabh.status_code == 200
    b_nabh = r_nabh.json()
    assert b_nabh["subtotals"]["procedures_nabh_reference_total"] == 300.0
    assert b_nabh["subtotals"]["procedures_non_nabh_reference_total"] is None
    assert any("NABH accredited" in w for w in b_nabh["warnings"])

    # Both + missing rate + deleted procedure
    r_both = estimate_client.post(
        "/api/v1/cost-estimates",
        json={
            "items": [
                {
                    "item_type": "procedure",
                    "item_id": "CGHS_0003",
                    "quantity": 1,
                    "procedure_rate_basis": "both",
                },
                {
                    "item_type": "procedure",
                    "item_id": "CGHS_NULL_RATE",
                    "quantity": 1,
                    "procedure_rate_basis": "both",
                },
                {
                    "item_type": "procedure",
                    "item_id": "CGHS_0384",
                    "quantity": 1,
                    "procedure_rate_basis": "both",
                },
            ]
        },
    )
    assert r_both.status_code == 200
    b_both = r_both.json()
    assert b_both["subtotals"]["procedures_non_nabh_reference_total"] == 255.0
    assert b_both["subtotals"]["procedures_nabh_reference_total"] == 300.0
    assert b_both["subtotals"]["procedures_unavailable_count"] == 2
    assert b_both["items"][1]["availability_status"] == "missing_procedure_rate"
    assert b_both["items"][2]["availability_status"] == "excluded_deleted_or_cross_ref"


def test_medicines_decimal_rounding_unit_size_and_zero_mrp(
    estimate_client: TestClient,
) -> None:
    """Verify exact Decimal rounding (ROUND_HALF_UP), unit_size preservation, and zero-MRP guard."""
    resp = estimate_client.post(
        "/api/v1/cost-estimates",
        json={
            "items": [
                {"item_type": "medicine", "item_id": 1, "quantity": 3},
                {"item_type": "medicine", "item_id": 2, "quantity": "1.5"},
                {"item_type": "medicine", "item_id": 701, "quantity": 2},
            ]
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    # 10.32 * 3 = 30.96; 10.33 * 1.5 = 15.495 -> 15.50 (ROUND_HALF_UP); sum = 46.46
    assert body["items"][0]["unit_size"] == "10's"
    assert body["items"][0]["line_total"] == 30.96
    assert body["items"][1]["line_total"] == 15.50
    assert body["subtotals"]["medicines_mrp_reference_total"] == 46.46
    assert body["subtotals"]["medicines_calculable_count"] == 2
    assert body["subtotals"]["medicines_unavailable_count"] == 1

    zero_line = body["items"][2]
    assert zero_line["availability_status"] == "zero_mrp_not_published"
    assert zero_line["source_unit_price"] == 0.0
    assert zero_line["line_total"] is None
    assert "does not mean the medicine is free" in zero_line["warnings"][0]


def test_mixed_categories_duplicate_items_and_patient_payable_null(
    estimate_client: TestClient,
) -> None:
    """Verify mixed frameworks stay separate, duplicates are preserved, and payable total is null."""
    resp = estimate_client.post(
        "/api/v1/cost-estimates",
        json={
            "items": [
                {"item_type": "diagnostic", "item_id": "DIAG_0001", "quantity": 1},
                {"item_type": "diagnostic", "item_id": "DIAG_0001", "quantity": 2},
                {"item_type": "procedure", "item_id": "CGHS_0003", "quantity": 1},
                {"item_type": "medicine", "item_id": 1, "quantity": 1},
            ]
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["requested_items_count"] == 4
    assert body["subtotals"]["diagnostics_reference_total"] == 150.0
    assert body["subtotals"]["procedures_non_nabh_reference_total"] == 255.0
    assert body["subtotals"]["procedures_nabh_reference_total"] == 300.0
    assert body["subtotals"]["medicines_mrp_reference_total"] == 10.32
    assert body["patient_payable_total"] is None
    assert len(body["sources"]) == 3


def test_validation_errors_invalid_ids_and_client_price_rejection(
    estimate_client: TestClient,
) -> None:
    """Verify invalid IDs (404), bad types, bad quantities, and client-supplied prices (422)."""
    missing_resp = estimate_client.post(
        "/api/v1/cost-estimates",
        json={
            "items": [
                {"item_type": "diagnostic", "item_id": "DIAG_9999", "quantity": 1},
                {"item_type": "medicine", "item_id": 999999, "quantity": 1},
            ]
        },
    )
    assert missing_resp.status_code == 404
    assert missing_resp.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert len(missing_resp.json()["error"]["details"]["missing_items"]) == 2

    invalid_payloads = [
        {"items": [{"item_type": "unknown", "item_id": "X", "quantity": 1}]},
        {"items": [{"item_type": "diagnostic", "item_id": "DIAG_0001", "quantity": 0}]},
        {"items": [{"item_type": "diagnostic", "item_id": "DIAG_0001", "quantity": -2}]},
        {"items": [{"item_type": "diagnostic", "item_id": "DIAG_0001", "quantity": 1, "price": 1.0}]},
        {
            "items": [
                {
                    "item_type": "medicine",
                    "item_id": 1,
                    "quantity": 1,
                    "procedure_rate_basis": "nabh",
                }
            ]
        },
    ]
    for bad in invalid_payloads:
        r = estimate_client.post("/api/v1/cost-estimates", json=bad)
        assert r.status_code == 422
        assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_missing_source_metadata_handled_gracefully() -> None:
    """Verify missing Source row does not crash cost estimation."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    with SessionLocal() as db:
        db.add(
            MedicalService(
                service_id="SVC_1",
                service_type="Laboratory",
                category="General",
                service_name="TEST LAB",
                patient_guide="Test.",
                source_id="SRC_MISSING",
            )
        )
        db.add(
            DiagnosticPrice(
                diagnostic_id="DIAG_ORPHAN_SRC",
                service_id="SVC_1",
                price=Decimal("75.00"),
                currency="INR",
                price_type="reference_standard_rate",
                is_price_missing=False,
                remarks=None,
                effective_date=None,
                source_id="SRC_MISSING",
            )
        )
        db.commit()

    def override_get_db() -> Generator[Session, None, None]:
        with SessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            resp = client.post(
                "/api/v1/cost-estimates",
                json={
                    "items": [
                        {
                            "item_type": "diagnostic",
                            "item_id": "DIAG_ORPHAN_SRC",
                            "quantity": 2,
                        }
                    ]
                },
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["subtotals"]["diagnostics_reference_total"] == 150.0
        assert body["items"][0]["source_name"] is None
        assert body["items"][0]["source_metadata_status"] == "unavailable"
        assert body["items"][0]["pricing_scope"] is None
        assert body["items"][0]["pricing_scope_status"] == "unknown_unavailable"
        assert any("Source metadata" in w for w in body["warnings"])
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_currency_derived_from_db_mixed_and_missing_currency_handling() -> None:
    """Verify DB-derived currency, separate mixed-currency totals, missing currency, and NULL scope."""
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
                    source_id="SRC_INR",
                    source_name="INR Tariff Source",
                    original_url=None,
                    collection_date=None,
                    effective_date=None,
                    source_type="reference_tariff",
                    pricing_scope="Verified INR Scope",
                ),
                Source(
                    source_id="SRC_USD_UNVERIFIED",
                    source_name="USD Source Without Scope",
                    original_url=None,
                    collection_date=None,
                    effective_date=None,
                    source_type="reference_tariff",
                    pricing_scope=None,
                ),
            ]
        )
        db.flush()
        db.add_all(
            [
                MedicalService(
                    service_id="SVC_INR",
                    service_type="Laboratory",
                    category="Test",
                    service_name="INR Test",
                    patient_guide="Test.",
                    source_id="SRC_INR",
                ),
                MedicalService(
                    service_id="SVC_USD",
                    service_type="Laboratory",
                    category="Test",
                    service_name="USD Test",
                    patient_guide="Test.",
                    source_id="SRC_USD_UNVERIFIED",
                ),
                MedicalService(
                    service_id="SVC_NOCURR",
                    service_type="Laboratory",
                    category="Test",
                    service_name="Blank Currency Test",
                    patient_guide="Test.",
                    source_id="SRC_INR",
                ),
            ]
        )
        db.flush()
        db.add_all(
            [
                DiagnosticPrice(
                    diagnostic_id="DIAG_INR",
                    service_id="SVC_INR",
                    price=Decimal("100.00"),
                    currency="INR",
                    price_type="reference_standard_rate",
                    is_price_missing=False,
                    remarks=None,
                    effective_date=None,
                    source_id="SRC_INR",
                ),
                DiagnosticPrice(
                    diagnostic_id="DIAG_USD",
                    service_id="SVC_USD",
                    price=Decimal("25.00"),
                    currency="USD",
                    price_type="foreign_tariff",
                    is_price_missing=False,
                    remarks=None,
                    effective_date=None,
                    source_id="SRC_USD_UNVERIFIED",
                ),
                DiagnosticPrice(
                    diagnostic_id="DIAG_BLANK_CURR",
                    service_id="SVC_NOCURR",
                    price=Decimal("50.00"),
                    currency="",
                    price_type="reference_standard_rate",
                    is_price_missing=False,
                    remarks=None,
                    effective_date=None,
                    source_id="SRC_INR",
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
            # 1. Single USD currency derived from DB + NULL pricing scope flagged unknown_unavailable
            r_usd = client.post(
                "/api/v1/cost-estimates",
                json={"items": [{"item_type": "diagnostic", "item_id": "DIAG_USD", "quantity": 2}]},
            )
            assert r_usd.status_code == 200
            b_usd = r_usd.json()
            assert b_usd["currency"] == "USD"
            assert b_usd["currency_status"] == "single_currency"
            assert b_usd["subtotals"]["diagnostics_reference_total"] == 50.0
            assert b_usd["items"][0]["pricing_scope"] is None
            assert b_usd["items"][0]["pricing_scope_status"] == "unknown_unavailable"

            # 2. Mixed INR + USD must NOT combine into a single scalar total
            r_mix = client.post(
                "/api/v1/cost-estimates",
                json={
                    "items": [
                        {"item_type": "diagnostic", "item_id": "DIAG_INR", "quantity": 1},
                        {"item_type": "diagnostic", "item_id": "DIAG_USD", "quantity": 2},
                    ]
                },
            )
            assert r_mix.status_code == 200
            b_mix = r_mix.json()
            assert b_mix["currency"] is None
            assert b_mix["currency_status"] == "mixed_currencies"
            assert b_mix["subtotals"]["diagnostics_reference_total"] is None
            assert b_mix["subtotals"]["diagnostics_reference_totals_by_currency"] == {
                "INR": 100.0,
                "USD": 50.0,
            }

            # 3. Missing/blank currency must not compute a total or fabricate INR
            r_blank = client.post(
                "/api/v1/cost-estimates",
                json={
                    "items": [
                        {"item_type": "diagnostic", "item_id": "DIAG_BLANK_CURR", "quantity": 1}
                    ]
                },
            )
            assert r_blank.status_code == 200
            b_blank = r_blank.json()
            assert b_blank["currency"] is None
            assert b_blank["currency_status"] == "unavailable"
            assert b_blank["subtotals"]["diagnostics_reference_total"] is None
            assert b_blank["items"][0]["availability_status"] == "missing_currency"
            assert b_blank["items"][0]["line_total"] is None
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
