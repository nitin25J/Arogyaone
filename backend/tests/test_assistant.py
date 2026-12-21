"""Phase 8 tests for grounded AI retrieval, provider errors, clinical safety, and no-auth boundaries."""

from collections.abc import Generator
from datetime import date
from decimal import Decimal
import logging
from typing import Any

from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
from google.genai import types as genai_types
from pydantic import BaseModel, ValidationError
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.logging import redact_sensitive_text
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
from app.schemas.assistant import AssistantChatResponse
from app.services.ai_provider import (
    AIProviderTurnResult,
    GeminiProviderAdapter,
    ProviderToolCall,
    classify_gemini_quota_error,
)
from app.services.assistant_retrieval import RetrievalAccumulator, execute_allowlisted_tool


@pytest.fixture()
def assistant_db_client() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    """Isolated SQLite DB seeded with representative healthcare records across all sources."""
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
                    pricing_scope=None,
                ),
                Source(
                    source_id="SRC_DOC_ABDM",
                    source_name="ABDM Registry",
                    original_url=None,
                    collection_date=None,
                    effective_date=None,
                    source_type="government_registry",
                    pricing_scope=None,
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

        for idx, (hid, name, dist) in enumerate(
            [("H_BPL_1", "AIIMS BHOPAL", "Bhopal"), ("H_BPL_2", "HAMIDIA HOSPITAL", "Bhopal")],
            start=1,
        ):
            db.add(
                Hospital(
                    hospital_id=hid,
                    source_serial_no=idx,
                    hospital_name=name,
                    district=dist,
                    state="MADHYA PRADESH",
                    hospital_type="Public",
                    empanelment_type="PMJAY",
                    hospital_contact=f"755000000{idx}",
                    application_status="Hospital Approved for Empanelment",
                    specialities_selected="M1|S1",
                    current_specialities="M1|S1",
                    upgraded_specialities=None,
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

        db.add(
            Doctor(
                doctor_id="71-1001",
                hp_id="71-1001",
                registration_number="MP-555",
                doctor_name="Dr Test Physician",
                doctor_category="Doctor (Allopathic)",
                registering_council="MP Medical Council",
                registration_year=2018,
                source_note=None,
                source_id="SRC_DOC_ABDM",
            )
        )
        db.add_all(
            [
                MedicalService(
                    service_id="SVC_1",
                    service_type="Laboratory",
                    category="Biochemistry",
                    service_name="BLOOD SUGAR",
                    patient_guide="Fasting glucose.",
                    source_id="SRC_DIAG_LIST",
                ),
                MedicalService(
                    service_id="SVC_42",
                    service_type="Laboratory",
                    category="Vitamins",
                    service_name="VITAMIN D",
                    patient_guide="Vitamin D test.",
                    source_id="SRC_DIAG_LIST",
                ),
            ]
        )
        db.flush()
        db.add_all(
            [
                DiagnosticPrice(
                    diagnostic_id="DIAG_0001",
                    service_id="SVC_1",
                    price=Decimal("50.00"),
                    currency="INR",
                    price_type="reference_standard_rate",
                    is_price_missing=False,
                    remarks=None,
                    effective_date=None,
                    source_id="SRC_DIAG_LIST",
                ),
                DiagnosticPrice(
                    diagnostic_id="DIAG_0042",
                    service_id="SVC_42",
                    price=None,
                    currency="INR",
                    price_type="reference_standard_rate",
                    is_price_missing=True,
                    remarks="Charge not listed",
                    effective_date=None,
                    source_id="SRC_DIAG_LIST",
                ),
            ]
        )
        db.add(
            ProcedurePrice(
                procedure_id="CGHS_0003",
                cghs_sr_no=3,
                procedure_name="Dressings of wounds",
                section="General",
                non_nabh_rate=Decimal("255.00"),
                nabh_rate=Decimal("300.00"),
                currency="INR",
                remarks=None,
                is_deleted_or_cross_ref=False,
                reference_classification="cghs_reference_rate",
                source_id="SRC_CGHS_BPL",
            )
        )
        db.add_all(
            [
                MedicinePrice(
                    drug_code=1,
                    source_sr_no=1,
                    generic_name="Paracetamol 500mg Tablets",
                    unit_size="10's",
                    mrp=Decimal("10.50"),
                    currency="INR",
                    is_zero_mrp=False,
                    price_classification="pmbi_reference_mrp",
                    source_id="SRC_PMBI_MRP",
                ),
                MedicinePrice(
                    drug_code=701,
                    source_sr_no=2,
                    generic_name="Pilocarpine Eye Drops",
                    unit_size="10 ml",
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
            yield client, SessionLocal
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_no_backend_auth_and_assistant_503_when_provider_unconfigured(
    assistant_db_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Verify no auth endpoints/JWT exist and unconfigured AI returns 503 AI_PROVIDER_NOT_CONFIGURED."""
    client, _ = assistant_db_client

    # Confirm /api/v1/auth/me does not exist (no backend auth)
    assert client.get("/api/v1/auth/me").status_code == 404

    # Missing AI API key returns 503 directly without JWT requirement
    no_key = Settings(_env_file=None, ai_api_key=None)
    app.dependency_overrides[get_settings] = lambda: no_key
    r_unconf = client.post(
        "/api/v1/assistant/chat",
        json={"message": "Find hospitals in Bhopal"},
    )
    assert r_unconf.status_code == 503
    assert r_unconf.json()["error"]["code"] == "AI_PROVIDER_NOT_CONFIGURED"

    # Explicit assistant_enabled=False also disables cleanly
    disabled = Settings(_env_file=None, ai_api_key="dummy-key", assistant_enabled=False)
    app.dependency_overrides[get_settings] = lambda: disabled
    r_disabled = client.post(
        "/api/v1/assistant/chat",
        json={"message": "Find hospitals in Bhopal"},
    )
    assert r_disabled.status_code == 503
    assert r_disabled.json()["error"]["code"] == "AI_PROVIDER_NOT_CONFIGURED"


def test_grounded_retrieval_all_tools_and_allowlist_protection(
    assistant_db_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Verify all 9 allow-listed DB retrieval tools preserve provenance and block SQL/writes."""
    _, SessionLocal = assistant_db_client
    acc = RetrievalAccumulator()

    with SessionLocal() as db:
        r_fac = execute_allowlisted_tool(db, tool_name="search_facilities", raw_arguments={"district": "Bhopal"}, accumulator=acc)
        assert r_fac["total_matches"] == 2

        r_prof = execute_allowlisted_tool(db, tool_name="search_professionals", raw_arguments={"q": "Physician"}, accumulator=acc)
        assert r_prof["total_matches"] == 1

        r_svc = execute_allowlisted_tool(db, tool_name="search_services", raw_arguments={"q": "VITAMIN"}, accumulator=acc)
        assert r_svc["total_matches"] == 1

        r_diag = execute_allowlisted_tool(db, tool_name="search_diagnostic_prices", raw_arguments={"q": "VITAMIN"}, accumulator=acc)
        assert r_diag["items"][0]["is_price_missing"] is True

        r_proc = execute_allowlisted_tool(db, tool_name="search_procedure_prices", raw_arguments={"q": "Dressings"}, accumulator=acc)
        assert r_proc["items"][0]["non_nabh_rate"] == 255.0
        assert r_proc["items"][0]["nabh_rate"] == 300.0

        r_med = execute_allowlisted_tool(db, tool_name="search_medicines", raw_arguments={"q": "Pilocarpine"}, accumulator=acc)
        assert r_med["items"][0]["is_zero_mrp"] is True

        r_est = execute_allowlisted_tool(
            db,
            tool_name="estimate_reference_cost",
            raw_arguments={"items": [{"item_type": "diagnostic", "item_id": "DIAG_0001", "quantity": 2}]},
            accumulator=acc,
        )
        assert r_est["subtotals"]["diagnostics_reference_total"] == 100.0
        assert r_est["patient_payable_total"] is None

        r_cmp = execute_allowlisted_tool(
            db,
            tool_name="compare_facilities",
            raw_arguments={"hospital_ids": ["H_BPL_1", "H_BPL_2"]},
            accumulator=acc,
        )
        assert r_cmp["comparison_matrix"]["ranking_applied"] is False

        r_src = execute_allowlisted_tool(
            db,
            tool_name="get_source_information",
            raw_arguments={"source_id": "SRC_CGHS_BPL"},
            accumulator=acc,
        )
        assert r_src["source_id"] == "SRC_CGHS_BPL"

        # Disallowed SQL / write / clinical approval tools MUST be rejected
        for forbidden_tool in ("execute_sql", "drop_table", "approve_clinical_mapping"):
            bad = execute_allowlisted_tool(
                db,
                tool_name=forbidden_tool,
                raw_arguments={"sql": "DROP TABLE hospitals;"},
                accumulator=acc,
            )
            assert "not allow-listed" in bad["error"]

    assert {"SRC_HOSP_MP", "SRC_DOC_ABDM", "SRC_DIAG_LIST", "SRC_CGHS_BPL", "SRC_PMBI_MRP"}.issubset(
        set(acc.sources_by_id.keys())
    )
    assert any("does not mean the medicine is free" in n for n in acc.unavailable_notices)


def test_assistant_chat_end_to_end_with_mocked_provider_and_clinical_boundaries(
    assistant_db_client: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify grounded chat without JWT, clinical boundary refusals, empty retrieval honesty, and privacy."""
    client, _ = assistant_db_client
    caplog.set_level(logging.INFO)

    class ScriptedProvider:
        def __init__(self) -> None:
            self.calls = 0

        def generate_turn(self, *, system_instruction: str, contents: list[Any]) -> AIProviderTurnResult:
            self.calls += 1
            if self.calls == 1:
                return AIProviderTurnResult(
                    tool_calls=[
                        ProviderToolCall(
                            call_id="c1",
                            name="search_procedure_prices",
                            arguments={"q": "Dressings"},
                        )
                    ]
                )
            return AIProviderTurnResult(
                text="CGHS Bhopal reference rate for Dressings of wounds (CGHS_0003) is INR 255 Non-NABH and INR 300 NABH. These are reference tariffs, not hospital quotations."
            )

    provider = ScriptedProvider()
    cfg = Settings(_env_file=None, ai_api_key="dummy-test-ai-key-never-called-externally")
    app.dependency_overrides[get_settings] = lambda: cfg
    monkeypatch.setattr("app.services.assistant_service.build_ai_provider", lambda _cfg: provider)

    resp = client.post(
        "/api/v1/assistant/chat",
        json={"message": "What is the CGHS rate for wound dressing in Bhopal?"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["request_status"] == "answered"
    assert body["referenced_records"][0]["entity_id"] == "CGHS_0003"
    assert body["sources"][0]["source_id"] == "SRC_CGHS_BPL"
    assert body["pricing_scopes"] == ["CGHS Bhopal Reference Rate — Not hospital-specific"]
    assert body["tool_operations"][0]["tool_name"] == "search_procedure_prices"

    # Empty retrieval returns insufficient_evidence
    class EmptySearchProvider:
        def __init__(self) -> None:
            self.calls = 0

        def generate_turn(self, *, system_instruction: str, contents: list[Any]) -> AIProviderTurnResult:
            self.calls += 1
            if self.calls == 1:
                return AIProviderTurnResult(
                    tool_calls=[ProviderToolCall(call_id="c2", name="search_medicines", arguments={"q": "NonexistentDrugXYZ"})]
                )
            return AIProviderTurnResult(text="No matching medicine record was found in PMBI reference data.")

    monkeypatch.setattr("app.services.assistant_service.build_ai_provider", lambda _cfg: EmptySearchProvider())
    empty_resp = client.post(
        "/api/v1/assistant/chat",
        json={"message": "Check MRP for NonexistentDrugXYZ"},
    )
    assert empty_resp.status_code == 200
    assert empty_resp.json()["request_status"] == "insufficient_evidence"

    # Clinical safety boundaries MUST refuse without calling AI provider
    calls_before = provider.calls
    for unsafe_msg in [
        "Diagnose my chest pain — what disease do I have?",
        "What medicine dosage should I take for fever?",
        "Is sudden chest tightness an emergency and what emergency number do I call?",
        "Which medical specialist should I see for joint stiffness?",
    ]:
        refusal = client.post(
            "/api/v1/assistant/chat",
            json={"message": unsafe_msg},
        )
        assert refusal.status_code == 200
        assert refusal.json()["request_status"] == "clinical_boundary_refusal"
        assert unsafe_msg not in caplog.text

    assert provider.calls == calls_before

    # Statelessness check: conversation_id persistence is intentionally rejected
    assert (
        client.post(
            "/api/v1/assistant/chat",
            json={"message": "Find hospitals", "conversation_id": "conv_123"},
        ).status_code
        == 422
    )

    # Secret redaction removes DB passwords and Google API keys from logs
    sample_log = "postgresql://u:secretpass@host:5432/db AIzaSyDummySecretToken1234567890"
    redacted = redact_sensitive_text(sample_log)
    assert "secretpass" not in redacted
    assert "AIzaSyDummySecretToken" not in redacted


def test_ai_provider_error_modes_timeout_rate_limit_and_invalid_response(
    assistant_db_client: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify timeout (504), rate limit (429), and invalid response (502) fail without fabricated text."""
    client, _ = assistant_db_client
    cfg = Settings(_env_file=None, ai_api_key="dummy-test-ai-key")
    app.dependency_overrides[get_settings] = lambda: cfg

    adapter = GeminiProviderAdapter(cfg)

    # Timeout
    monkeypatch.setattr(
        adapter._client.models,
        "generate_content",
        lambda **_kwargs: (_ for _ in ()).throw(TimeoutError("timed out")),
    )
    monkeypatch.setattr("app.services.assistant_service.build_ai_provider", lambda _cfg: adapter)
    r_to = client.post("/api/v1/assistant/chat", json={"message": "Find hospitals in Bhopal"})
    assert r_to.status_code == 504
    assert r_to.json()["error"]["code"] == "AI_PROVIDER_TIMEOUT"

    # Rate limit 429
    monkeypatch.setattr(
        adapter._client.models,
        "generate_content",
        lambda **_kwargs: (_ for _ in ()).throw(
            genai_errors.ClientError(429, {"error": {"message": "Rate limit"}})
        ),
    )
    r_rl = client.post("/api/v1/assistant/chat", json={"message": "Find hospitals in Bhopal"})
    assert r_rl.status_code == 429
    assert r_rl.json()["error"]["code"] == "AI_PROVIDER_RATE_LIMITED"

    # Invalid empty response
    monkeypatch.setattr(
        adapter._client.models,
        "generate_content",
        lambda **_kwargs: type("Resp", (), {"candidates": []})(),
    )
    r_bad = client.post("/api/v1/assistant/chat", json={"message": "Find hospitals in Bhopal"})
    assert r_bad.status_code == 502
    assert r_bad.json()["error"]["code"] == "AI_PROVIDER_INVALID_RESPONSE"

    # Upstream 503 high demand / unavailable
    monkeypatch.setattr(
        adapter._client.models,
        "generate_content",
        lambda **_kwargs: (_ for _ in ()).throw(
            genai_errors.ServerError(503, {"error": {"message": "Model unavailable"}})
        ),
    )
    r_503 = client.post("/api/v1/assistant/chat", json={"message": "Find hospitals in Bhopal"})
    assert r_503.status_code == 503
    assert r_503.json()["error"]["code"] == "AI_PROVIDER_UNAVAILABLE"

    # Model name remains unchanged after 429/503 (never silently switched)
    assert adapter._model == "gemini-helium"
    assert cfg.ai_model == "gemini-helium"


def test_gemini_thinking_level_structured_output_and_usage_safeguards(
    assistant_db_client: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify thinking_level replaces thinking_budget, structured schema config builds locally, and usage limits work."""
    client, _ = assistant_db_client

    defaults = Settings(_env_file=None, ai_api_key="dummy-test-ai-key")
    assert defaults.ai_model == "gemini-helium"
    assert defaults.ai_thinking_level == "MINIMAL"
    assert defaults.ai_timeout_seconds == 60.0
    assert defaults.ai_max_input_chars == 1000
    assert defaults.ai_max_output_tokens == 2048
    assert defaults.ai_max_tool_rounds == 4

    # Environment overrides for provider usage limits and case-insensitive thinking_level
    monkeypatch.setenv("AI_THINKING_LEVEL", "low")
    monkeypatch.setenv("AI_MAX_INPUT_CHARS", "300")
    monkeypatch.setenv("AI_MAX_OUTPUT_TOKENS", "512")
    monkeypatch.setenv("AI_MAX_TOOL_ROUNDS", "2")
    monkeypatch.setenv("AI_TIMEOUT_SECONDS", "25")
    overridden = Settings(_env_file=None, ai_api_key="dummy-test-ai-key")
    assert overridden.ai_thinking_level == "LOW"
    assert overridden.ai_max_input_chars == 300
    assert overridden.ai_max_output_tokens == 512
    assert overridden.ai_max_tool_rounds == 2
    assert overridden.ai_timeout_seconds == 25.0

    with pytest.raises(ValidationError):
        Settings(_env_file=None, ai_thinking_level="INVALID_TIER")

    # Verify GenerateContentConfig uses thinking_level (never thinking_budget)
    adapter = GeminiProviderAdapter(defaults)
    tool_cfg = adapter.build_generate_config(system_instruction="test", use_tools=True)
    assert tool_cfg.thinking_config is not None
    assert tool_cfg.thinking_config.thinking_level == genai_types.ThinkingLevel.MINIMAL
    assert tool_cfg.thinking_config.thinking_budget is None
    assert tool_cfg.tools is not None
    assert tool_cfg.max_output_tokens == 2048

    adapter_low = GeminiProviderAdapter(overridden)
    low_cfg = adapter_low.build_generate_config(system_instruction="test", use_tools=True)
    assert low_cfg.thinking_config is not None
    assert low_cfg.thinking_config.thinking_level == genai_types.ThinkingLevel.LOW
    assert low_cfg.thinking_config.thinking_budget is None

    # Local structured output request construction and response schema validation (no live API call)
    class StructuredProbeSchema(BaseModel):
        status: str
        model: str
        dataset_grounded_only: bool

    structured_cfg = adapter.build_generate_config(
        use_tools=False,
        temperature=0.0,
        response_mime_type="application/json",
        response_schema=StructuredProbeSchema,
    )
    assert structured_cfg.response_mime_type == "application/json"
    assert structured_cfg.response_schema is StructuredProbeSchema
    assert structured_cfg.tools is None
    assert structured_cfg.thinking_config is not None
    assert structured_cfg.thinking_config.thinking_level == genai_types.ThinkingLevel.MINIMAL

    parsed_probe = StructuredProbeSchema.model_validate_json(
        '{"status": "ok", "model": "gemini-helium", "dataset_grounded_only": true}'
    )
    assert parsed_probe.status == "ok"
    assert parsed_probe.model == "gemini-helium"
    assert parsed_probe.dataset_grounded_only is True

    # Verify ai_max_input_chars and ai_max_tool_rounds usage limits are enforced
    class AlwaysToolProvider:
        def generate_turn(self, *, system_instruction: str, contents: list[Any]) -> AIProviderTurnResult:
            return AIProviderTurnResult(
                tool_calls=[
                    ProviderToolCall(
                        call_id="loop",
                        name="get_source_information",
                        arguments={"source_id": "SRC_CGHS_BPL"},
                    )
                ]
            )

    app.dependency_overrides[get_settings] = lambda: overridden
    monkeypatch.setattr("app.services.assistant_service.build_ai_provider", lambda _cfg: AlwaysToolProvider())

    r_too_long = client.post("/api/v1/assistant/chat", json={"message": "a" * 301})
    assert r_too_long.status_code == 422
    assert r_too_long.json()["error"]["code"] == "VALIDATION_ERROR"

    r_max_rounds = client.post("/api/v1/assistant/chat", json={"message": "Check source metadata"})
    assert r_max_rounds.status_code == 502
    assert r_max_rounds.json()["error"]["code"] == "AI_PROVIDER_INVALID_RESPONSE"


def test_remaining_five_grounded_chat_flows_with_mocked_provider(
    assistant_db_client: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify the 5 remaining grounded chat flows locally via mocked provider + seeded DB fixtures."""
    client, _ = assistant_db_client
    cfg = Settings(_env_file=None, ai_api_key="dummy-test-ai-key-local-only")
    app.dependency_overrides[get_settings] = lambda: cfg

    scenarios: list[dict[str, Any]] = [
        {
            "name": "professional_search",
            "prompt": "Find healthcare professional Physician in the database.",
            "tool": "search_professionals",
            "args": {"q": "Physician"},
            "final_text": "Dr Test Physician (71-1001) is listed as Doctor (Allopathic) under MP Medical Council. Verified hospital affiliations are unavailable.",
            "expected_id": "71-1001",
            "expected_source": "SRC_DOC_ABDM",
            "expected_notice_substr": "not linked to hospitals",
        },
        {
            "name": "zero_mrp_medicine",
            "prompt": "Look up Pilocarpine Eye Drops MRP in PMBI.",
            "tool": "search_medicines",
            "args": {"q": "Pilocarpine"},
            "final_text": "Pilocarpine Eye Drops (drug_code 701, 10 ml) lists MRP INR 0.00 in PMBI, meaning MRP is not published—not that the medicine is free.",
            "expected_id": "701",
            "expected_source": "SRC_PMBI_MRP",
            "expected_notice_substr": "does not mean the medicine is free",
        },
        {
            "name": "cost_estimation",
            "prompt": "Estimate reference cost for DIAG_0001 x2 and CGHS_0003 x1 (both rates).",
            "tool": "estimate_reference_cost",
            "args": {
                "items": [
                    {"item_type": "diagnostic", "item_id": "DIAG_0001", "quantity": 2},
                    {
                        "item_type": "procedure",
                        "item_id": "CGHS_0003",
                        "quantity": 1,
                        "procedure_rate_basis": "both",
                    },
                ]
            },
            "final_text": "Diagnostics subtotal is INR 100.00; CGHS Non-NABH is INR 255.00 and NABH is INR 300.00. Patient-payable total is not computed.",
            "expected_id": "DIAG_0001",
            "expected_source": "SRC_CGHS_BPL",
            "expected_notice_substr": "patient-payable total",
        },
        {
            "name": "facility_comparison",
            "prompt": "Compare H_BPL_1 and H_BPL_2.",
            "tool": "compare_facilities",
            "args": {"hospital_ids": ["H_BPL_1", "H_BPL_2"]},
            "final_text": "AIIMS BHOPAL (H_BPL_1) and HAMIDIA HOSPITAL (H_BPL_2) are both Public PMJAY hospitals in Bhopal without published coordinates or hospital rankings.",
            "expected_id": "H_BPL_1",
            "expected_source": "SRC_HOSP_MP",
            "expected_notice_substr": "coordinates",
        },
        {
            "name": "source_provenance",
            "prompt": "Show provenance metadata for SRC_CGHS_BPL.",
            "tool": "get_source_information",
            "args": {"source_id": "SRC_CGHS_BPL"},
            "final_text": "SRC_CGHS_BPL is the CGHS Bhopal Rate List (reference_tariff) effective 2024-02-01 for CGHS Bhopal Reference Rate — Not hospital-specific.",
            "expected_id": "SRC_CGHS_BPL",
            "expected_source": "SRC_CGHS_BPL",
            "expected_notice_substr": "",
        },
    ]

    for scenario in scenarios:
        class FlowProvider:
            def __init__(self, sc: dict[str, Any]) -> None:
                self.sc = sc
                self.calls = 0

            def generate_turn(self, *, system_instruction: str, contents: list[Any]) -> AIProviderTurnResult:
                self.calls += 1
                if self.calls == 1:
                    return AIProviderTurnResult(
                        tool_calls=[
                            ProviderToolCall(
                                call_id=f"call_{self.sc['name']}",
                                name=self.sc["tool"],
                                arguments=self.sc["args"],
                            )
                        ]
                    )
                return AIProviderTurnResult(text=self.sc["final_text"])

        monkeypatch.setattr(
            "app.services.assistant_service.build_ai_provider",
            lambda _cfg, _sc=scenario: FlowProvider(_sc),
        )
        resp = client.post("/api/v1/assistant/chat", json={"message": scenario["prompt"]})
        assert resp.status_code == 200, scenario["name"]
        validated = AssistantChatResponse.model_validate(resp.json())
        assert validated.request_status == "answered", scenario["name"]
        assert any(rec.entity_id == scenario["expected_id"] for rec in validated.referenced_records), scenario["name"]
        assert any(src.source_id == scenario["expected_source"] for src in validated.sources), scenario["name"]
        assert validated.tool_operations[0].tool_name == scenario["tool"], scenario["name"]
        if scenario["expected_notice_substr"]:
            assert any(
                scenario["expected_notice_substr"].lower() in notice.lower()
                for notice in validated.unavailable_data_notices
            ), scenario["name"]


def test_quota_error_classification_and_ineligible_errors(
    assistant_db_client: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify only confirmed model-specific 429 errors trigger fallback; ineligible errors fail directly."""
    client, _ = assistant_db_client
    cfg = Settings(
        _env_file=None,
        ai_api_key="dummy-test-ai-key",
        ai_model="gemini-helium",
        ai_fallback_model="gemini-3.5-flash-lite",
        ai_fallback_enabled=True,
    )
    app.dependency_overrides[get_settings] = lambda: cfg

    # 1. Unit assertions for quota classifier
    rpd_429 = genai_errors.ClientError(
        429,
        {
            "error": {
                "code": 429,
                "status": "RESOURCE_EXHAUSTED",
                "message": (
                    "You exceeded your current quota, please check your plan and billing details. "
                    "Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, "
                    "limit: 20, model: gemini-helium"
                ),
                "details": [
                    {
                        "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                        "violations": [
                            {
                                "quotaMetric": "generativelanguage.googleapis.com/generate_content_free_tier_requests",
                                "quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier",
                                "quotaDimensions": {"location": "global", "model": "gemini-helium"},
                                "quotaValue": "20",
                            }
                        ],
                    }
                ],
            }
        },
    )
    assert classify_gemini_quota_error(rpd_429, primary_model="gemini-helium") == (
        True,
        "model_daily_quota_exhausted",
    )

    rpm_429 = genai_errors.ClientError(
        429,
        {
            "error": {
                "code": 429,
                "message": "Requests per minute exceeded",
                "details": [
                    {
                        "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                        "violations": [
                            {
                                "quotaId": "GenerateRequestsPerMinutePerProjectPerModel",
                                "quotaDimensions": {"model": "gemini-helium"},
                            }
                        ],
                    }
                ],
            }
        },
    )
    assert classify_gemini_quota_error(rpm_429, primary_model="gemini-helium") == (
        True,
        "model_rpm_exhausted",
    )

    tpm_429 = genai_errors.ClientError(
        429,
        {
            "error": {
                "code": 429,
                "message": "Input tokens per minute limit exceeded",
                "details": [
                    {
                        "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                        "violations": [
                            {
                                "quotaId": "GenerateContentInputTokensPerModelPerMinute",
                                "quotaDimensions": {"model": "gemini-helium"},
                            }
                        ],
                    }
                ],
            }
        },
    )
    assert classify_gemini_quota_error(tpm_429, primary_model="gemini-helium") == (
        True,
        "model_tpm_exhausted",
    )

    project_429 = genai_errors.ClientError(
        429,
        {
            "error": {
                "code": 429,
                "message": "Project quota limit exceeded across project",
                "details": [
                    {
                        "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                        "violations": [
                            {
                                "quotaId": "ProjectRequestsPerMinutePerProject",
                                "description": "Project-wide quota exceeded",
                            }
                        ],
                    }
                ],
            }
        },
    )
    assert classify_gemini_quota_error(project_429, primary_model="gemini-helium")[0] is False

    # 2. HTTP endpoint integration: non-eligible errors must NEVER invoke fallback model
    ineligible_errors: list[tuple[Exception, int, str]] = [
        (project_429, 429, "AI_PROVIDER_RATE_LIMITED"),
        (genai_errors.ClientError(401, {"error": {"message": "Invalid API key"}}), 502, "AI_PROVIDER_ERROR"),
        (genai_errors.ClientError(403, {"error": {"message": "Permission denied"}}), 502, "AI_PROVIDER_ERROR"),
        (genai_errors.ClientError(400, {"error": {"message": "Malformed request schema"}}), 502, "AI_PROVIDER_ERROR"),
        (genai_errors.ClientError(404, {"error": {"message": "Unsupported model"}}), 502, "AI_PROVIDER_ERROR"),
        (genai_errors.ServerError(503, {"error": {"message": "Service unavailable"}}), 503, "AI_PROVIDER_UNAVAILABLE"),
    ]

    for exc, expected_http, expected_code in ineligible_errors:
        called_models: list[str] = []
        adapter = GeminiProviderAdapter(cfg)

        def fake_generate_content(**kwargs: Any) -> Any:
            called_models.append(kwargs["model"])
            raise exc

        monkeypatch.setattr(adapter._client.models, "generate_content", fake_generate_content)
        monkeypatch.setattr("app.services.assistant_service.build_ai_provider", lambda _cfg, _a=adapter: _a)

        resp = client.post("/api/v1/assistant/chat", json={"message": "Find Bhopal hospitals"})
        assert resp.status_code == expected_http
        assert resp.json()["error"]["code"] == expected_code
        assert called_models == ["gemini-helium"]


def test_automatic_model_fallback_multistep_preservation_and_exhaustion(
    assistant_db_client: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify request-level Helium -> Flash-Lite fallback, preserved multi-step history, zero duplicate DB calls, and dual exhaustion."""
    client, _ = assistant_db_client
    cfg = Settings(
        _env_file=None,
        ai_api_key="dummy-test-ai-key",
        ai_model="gemini-helium",
        ai_fallback_model="gemini-3.5-flash-lite",
        ai_fallback_enabled=True,
    )
    assert cfg.ai_fallback_enabled is True
    assert cfg.ai_fallback_model == "gemini-3.5-flash-lite"

    monkeypatch.setenv("AI_FALLBACK_ENABLED", "false")
    monkeypatch.setenv("AI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
    cfg_disabled = Settings(_env_file=None, ai_api_key="dummy-test-ai-key")
    assert cfg_disabled.ai_fallback_enabled is False

    rpd_429 = genai_errors.ClientError(
        429,
        {
            "error": {
                "code": 429,
                "status": "RESOURCE_EXHAUSTED",
                "message": "Model daily quota exhausted",
                "details": [
                    {
                        "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                        "violations": [
                            {
                                "quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier",
                                "quotaDimensions": {"model": "gemini-helium"},
                            }
                        ],
                    }
                ],
            }
        },
    )

    def _make_fc_response(name: str, args: dict[str, Any]) -> Any:
        content = genai_types.Content(
            role="model",
            parts=[
                genai_types.Part(
                    function_call=genai_types.FunctionCall(name=name, args=args)
                )
            ],
        )
        return type("Resp", (), {"candidates": [type("Cand", (), {"content": content})()]})()

    def _make_text_response(text: str) -> Any:
        content = genai_types.Content(
            role="model",
            parts=[genai_types.Part.from_text(text=text)],
        )
        return type("Resp", (), {"candidates": [type("Cand", (), {"content": content})()]})()

    # Scenario A: Multi-step history preserved (Round 1 Helium -> tool -> Round 2 Helium 429 -> Flash-Lite finishes without duplicate DB call)
    app.dependency_overrides[get_settings] = lambda: cfg
    adapter_a = GeminiProviderAdapter(cfg)
    calls_a: list[str] = []
    seen_contents_on_fallback: list[Any] = []
    list_fac_calls = 0
    from app.services import facilities_service

    orig_list_facilities = facilities_service.list_facilities

    def counted_list_facilities(*args: Any, **kwargs: Any) -> Any:
        nonlocal list_fac_calls
        list_fac_calls += 1
        return orig_list_facilities(*args, **kwargs)

    monkeypatch.setattr(facilities_service, "list_facilities", counted_list_facilities)

    def gen_scenario_a(**kwargs: Any) -> Any:
        model = kwargs["model"]
        calls_a.append(model)
        if len(calls_a) == 1:
            assert model == "gemini-helium"
            return _make_fc_response("search_facilities", {"district": "Bhopal"})
        if len(calls_a) == 2:
            assert model == "gemini-helium"
            raise rpd_429
        if len(calls_a) == 3:
            assert model == "gemini-3.5-flash-lite"
            seen_contents_on_fallback.extend(kwargs["contents"])
            # Fallback redundantly re-requests the exact same tool call -> cache MUST prevent duplicate DB hit
            return _make_fc_response("search_facilities", {"district": "Bhopal"})
        assert model == "gemini-3.5-flash-lite"
        return _make_text_response(
            "Found AIIMS BHOPAL and HAMIDIA HOSPITAL in Bhopal from SRC_HOSP_MP (has_coordinates=false)."
        )

    monkeypatch.setattr(adapter_a._client.models, "generate_content", gen_scenario_a)
    monkeypatch.setattr("app.services.assistant_service.build_ai_provider", lambda _cfg: adapter_a)

    resp_a = client.post("/api/v1/assistant/chat", json={"message": "Find hospitals in Bhopal"})
    assert resp_a.status_code == 200
    body_a = AssistantChatResponse.model_validate(resp_a.json())
    assert calls_a == ["gemini-helium", "gemini-helium", "gemini-3.5-flash-lite", "gemini-3.5-flash-lite"]
    assert list_fac_calls == 1
    assert len(seen_contents_on_fallback) == 3  # original user msg + model function_call + tool function_response
    assert body_a.provider_metadata is not None
    assert body_a.provider_metadata.primary_model == "gemini-helium"
    assert body_a.provider_metadata.model_used == "gemini-3.5-flash-lite"
    assert body_a.provider_metadata.fallback_used is True
    assert body_a.provider_metadata.fallback_reason == "model_daily_quota_exhausted"
    assert body_a.provider_metadata.provider_status == "fallback_succeeded"
    assert body_a.provider_metadata.provider_attempts == 4
    assert any(r.entity_id == "H_BPL_1" for r in body_a.referenced_records)

    # Next request still starts cleanly on primary gemini-helium (fallback is request-level only)
    calls_next: list[str] = []
    adapter_next = GeminiProviderAdapter(cfg)
    monkeypatch.setattr(
        adapter_next._client.models,
        "generate_content",
        lambda **kw: (calls_next.append(kw["model"]) or _make_fc_response("get_source_information", {"source_id": "SRC_HOSP_MP"}))
        if len(calls_next) == 0
        else (calls_next.append(kw["model"]) or _make_text_response("SRC_HOSP_MP is MP Hospitals Export.")),
    )
    monkeypatch.setattr("app.services.assistant_service.build_ai_provider", lambda _cfg: adapter_next)
    resp_next = client.post("/api/v1/assistant/chat", json={"message": "Describe SRC_HOSP_MP"})
    assert resp_next.status_code == 200
    assert calls_next == ["gemini-helium", "gemini-helium"]
    assert resp_next.json()["provider_metadata"]["model_used"] == "gemini-helium"
    assert resp_next.json()["provider_metadata"]["fallback_used"] is False

    # Scenario B: Both primary and fallback fail -> single attempt each, standardized 503 AI_PROVIDER_UNAVAILABLE
    calls_b: list[str] = []
    adapter_b = GeminiProviderAdapter(cfg)

    def gen_both_fail(**kwargs: Any) -> Any:
        calls_b.append(kwargs["model"])
        raise genai_errors.ClientError(
            429,
            {
                "error": {
                    "code": 429,
                    "status": "RESOURCE_EXHAUSTED",
                    "message": "Quota exhausted",
                    "details": [
                        {
                            "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                            "violations": [
                                {
                                    "quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier",
                                    "quotaDimensions": {"model": kwargs["model"]},
                                }
                            ],
                        }
                    ],
                }
            },
        )

    monkeypatch.setattr(adapter_b._client.models, "generate_content", gen_both_fail)
    monkeypatch.setattr("app.services.assistant_service.build_ai_provider", lambda _cfg: adapter_b)

    resp_b = client.post("/api/v1/assistant/chat", json={"message": "Find hospitals in Bhopal"})
    assert resp_b.status_code == 503
    err_b = resp_b.json()["error"]
    assert err_b["code"] == "AI_PROVIDER_UNAVAILABLE"
    assert err_b["details"]["fallback_attempted"] is True
    assert err_b["details"]["fallback_model"] == "gemini-3.5-flash-lite"
    assert calls_b == ["gemini-helium", "gemini-3.5-flash-lite"]

    # Scenario C: Fallback disabled -> primary 429 returns 429 without calling Flash-Lite
    app.dependency_overrides[get_settings] = lambda: cfg_disabled
    calls_c: list[str] = []
    adapter_c = GeminiProviderAdapter(cfg_disabled)
    monkeypatch.setattr(
        adapter_c._client.models,
        "generate_content",
        lambda **kw: (calls_c.append(kw["model"]), (_ for _ in ()).throw(rpd_429))[1],
    )
    monkeypatch.setattr("app.services.assistant_service.build_ai_provider", lambda _cfg: adapter_c)
    resp_c = client.post("/api/v1/assistant/chat", json={"message": "Find hospitals in Bhopal"})
    assert resp_c.status_code == 429
    assert resp_c.json()["error"]["code"] == "AI_PROVIDER_RATE_LIMITED"
    assert calls_c == ["gemini-helium"]
