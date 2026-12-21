"""Phase 6 tests for evidence-based hospital facility comparison."""

from collections.abc import Generator
from datetime import date

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.dependencies import get_db
from app.main import app
from app.models import FacilityLocation, Hospital, Source


@pytest.fixture()
def comparison_client() -> Generator[TestClient, None, None]:
    """Isolated SQLite fixture with multiple hospitals and realistic missing links."""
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
                source_id="SRC_HOSP_MP",
                source_name="MP Hospitals Export",
                original_url=None,
                collection_date=date(2026, 12, 20),
                effective_date=None,
                source_type="government_registry",
            )
        )
        db.flush()

        for idx, (hid, name, dist, htype, emp, cur, upg) in enumerate(
            [
                ("H1", "AIIMS Bhopal", "Bhopal", "Public", "PMJAY", "M1|M2|S1|ER", "ER"),
                ("H2", "HAMIDIA HOSPITAL", "Bhopal", "Public", "PMJAY", "M1|M2|S4", None),
                ("H3", "INDORE CARE", "Indore", "Private(For Profit)", "Only CGHS", "M1|MC", "MC"),
                ("H4", "REWA MEDICAL", "Rewa", "Public", "PMJAY", "M1|S1", None),
                ("H5", "GWALIOR CLINIC", "Gwalior", "Private(Not For Profit)", "PMJAY", "M1|SO", "SO"),
                ("H6", "EXTRA SIXTH", "Bhopal", "Public", "PMJAY", "M1", None),
            ],
            start=1,
        ):
            db.add(
                Hospital(
                    hospital_id=hid,
                    source_serial_no=idx,
                    hospital_name=name,
                    district=dist,
                    state="MADHYA PRADESH",
                    hospital_type=htype,
                    empanelment_type=emp,
                    hospital_contact=f"900000000{idx}",
                    application_status="Hospital Approved for Empanelment",
                    specialities_selected="M1|M2",
                    current_specialities=cur,
                    upgraded_specialities=upg,
                    onboarded_convergence_scheme=False,
                    submitted_date=None,
                    status_updated_date=None,
                    source_id="SRC_HOSP_MP",
                )
            )
            db.flush()
            db.add(
                FacilityLocation(
                    hospital_id=hid,
                    address=None,
                    locality=None,
                    district=dist,
                    state="MADHYA PRADESH",
                    pin_code=None,
                    latitude=None,
                    longitude=None,
                    source_id="SRC_HOSP_MP",
                )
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


def test_compare_two_valid_facilities_and_missing_fields(
    comparison_client: TestClient,
) -> None:
    """Verify two-hospital comparison exposes verified data, unavailable fields, and no ranking."""
    resp = comparison_client.post(
        "/api/v1/comparisons/facilities",
        json={"hospital_ids": ["H1", "H2"]},
    )
    assert resp.status_code == 200
    body = resp.json()

    assert [f["hospital_id"] for f in body["facilities"]] == ["H1", "H2"]
    assert body["comparison_matrix"]["facility_count"] == 2
    assert body["comparison_matrix"]["same_district"] is True
    assert body["comparison_matrix"]["shared_specialty_codes"] == ["M1", "M2"]
    assert body["comparison_matrix"]["unique_specialty_codes_by_hospital"] == {
        "H1": ["ER", "S1"],
        "H2": ["S4"],
    }
    assert body["comparison_matrix"]["ranking_applied"] is False

    for fac in body["facilities"]:
        assert fac["location"]["address"] is None
        assert fac["location"]["has_coordinates"] is False
        assert fac["accreditations_count"] == 0
        assert fac["accreditations_available"] is False
        assert fac["linked_professionals_count"] == 0
        assert fac["affiliations_available"] is False

    assert set(body["unavailable_comparison_fields"]) == {
        "hospital_specific_diagnostic_prices",
        "hospital_specific_procedure_prices",
        "hospital_specific_medicine_prices",
        "verified_facility_service_catalogue",
        "doctor_affiliations",
        "accreditation_records",
        "verified_address_and_coordinates",
        "distance_or_proximity",
    }
    assert body["sources"][0]["source_id"] == "SRC_HOSP_MP"


def test_compare_up_to_five_facilities_and_max_limit(
    comparison_client: TestClient,
) -> None:
    """Verify 5 facilities succeed and >5 or <2 are rejected with 422."""
    ok_resp = comparison_client.post(
        "/api/v1/comparisons/facilities",
        json={"hospital_ids": ["H1", "H2", "H3", "H4", "H5"]},
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["comparison_matrix"]["facility_count"] == 5
    assert ok_resp.json()["comparison_matrix"]["same_district"] is False
    assert ok_resp.json()["comparison_matrix"]["shared_specialty_codes"] == ["M1"]

    too_many = comparison_client.post(
        "/api/v1/comparisons/facilities",
        json={"hospital_ids": ["H1", "H2", "H3", "H4", "H5", "H6"]},
    )
    assert too_many.status_code == 422
    assert too_many.json()["error"]["code"] == "VALIDATION_ERROR"

    too_few = comparison_client.post(
        "/api/v1/comparisons/facilities",
        json={"hospital_ids": ["H1"]},
    )
    assert too_few.status_code == 422


def test_compare_unknown_and_duplicate_facility_ids(
    comparison_client: TestClient,
) -> None:
    """Verify unknown IDs return 404 (never silently dropped) and duplicates return 400."""
    unknown_resp = comparison_client.post(
        "/api/v1/comparisons/facilities",
        json={"hospital_ids": ["H1", "H_DOES_NOT_EXIST"]},
    )
    assert unknown_resp.status_code == 404
    assert unknown_resp.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert unknown_resp.json()["error"]["details"]["missing_hospital_ids"] == [
        "H_DOES_NOT_EXIST"
    ]

    dup_resp = comparison_client.post(
        "/api/v1/comparisons/facilities",
        json={"hospital_ids": ["H1", "H1"]},
    )
    assert dup_resp.status_code == 400
    assert dup_resp.json()["error"]["code"] == "BAD_REQUEST"
