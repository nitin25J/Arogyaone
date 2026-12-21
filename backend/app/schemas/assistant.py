"""Pydantic v2 request and response schemas for the grounded AI assistant."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import SourceSummary


class AssistantChatRequest(BaseModel):
    """Stateless chat request payload for POST /api/v1/assistant/chat."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(
        min_length=2,
        max_length=4000,
        description="User question about Arogyaone facilities, professionals, services, or reference prices",
    )
    language: str | None = Field(
        default=None,
        min_length=2,
        max_length=16,
        description="Optional ISO language preference (e.g. en, hi)",
    )

    @field_validator("message")
    @classmethod
    def validate_message_non_blank(cls, value: str) -> str:
        """Normalize outer whitespace while rejecting empty queries."""
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("message must contain at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str | None) -> str | None:
        """Validate optional language tag."""
        if value is None:
            return None
        cleaned = value.strip().lower()
        if not cleaned or not cleaned.replace("-", "").isalpha():
            raise ValueError("language must be a valid alphabetic/hyphenated tag.")
        return cleaned


class AssistantRecordReference(BaseModel):
    """Single database record referenced by the assistant with exact provenance."""

    entity_type: str
    entity_id: str
    label: str
    source_id: str | None = None
    source_name: str | None = None
    pricing_scope: str | None = None
    notes: list[str] = Field(default_factory=list)


class AssistantToolExecution(BaseModel):
    """Record of an allow-listed read-only backend tool execution."""

    tool_name: str
    arguments: dict[str, Any]
    result_count: int = Field(ge=0)
    status: Literal["ok", "not_found", "validation_error"]


class AssistantProviderMetadata(BaseModel):
    """Safe non-sensitive operational metadata for primary/fallback model execution."""

    primary_model: str
    model_used: str | None = None
    fallback_model: str | None = None
    fallback_used: bool = False
    fallback_reason: str | None = None
    provider_status: Literal[
        "ok",
        "fallback_succeeded",
        "not_invoked_clinical_boundary",
    ] = "ok"
    provider_attempts: int = Field(default=0, ge=0)


class AssistantChatResponse(BaseModel):
    """Grounded AI assistant response preserving database truth and clinical boundaries."""

    request_status: Literal["answered", "insufficient_evidence", "clinical_boundary_refusal"]
    assistant_message: str
    referenced_records: list[AssistantRecordReference] = Field(default_factory=list)
    sources: list[SourceSummary] = Field(default_factory=list)
    pricing_scopes: list[str] = Field(default_factory=list)
    unavailable_data_notices: list[str] = Field(default_factory=list)
    tool_operations: list[AssistantToolExecution] = Field(default_factory=list)
    provider_metadata: AssistantProviderMetadata | None = None
    disclaimer: str
