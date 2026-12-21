"""Reusable AI provider adapter boundary using official Google Gemini SDK."""

from __future__ import annotations

from dataclasses import dataclass, field
import logging
from typing import Any, Protocol

from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types
import httpx

from app.core.config import Settings
from app.core.exceptions import AppException
from app.services.assistant_retrieval import ALLOWED_TOOLS


logger = logging.getLogger("arogyaone.ai")


@dataclass(frozen=True)
class ProviderToolCall:
    """Structured tool invocation requested by the LLM."""

    call_id: str | None
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class AIProviderTurnResult:
    """Normalized model output for a single assistant generation turn."""

    text: str | None = None
    tool_calls: list[ProviderToolCall] = field(default_factory=list)
    raw_model_content: Any = None


class ModelQuotaExhaustedError(AppException):
    """HTTP 429 error carrying structured classification for single-hop model fallback."""

    def __init__(
        self,
        *,
        quota_category: str,
        fallback_eligible: bool,
        message: str = "The AI provider rate limit was exceeded. Please try again later.",
    ) -> None:
        super().__init__(
            status_code=429,
            code="AI_PROVIDER_RATE_LIMITED",
            message=message,
        )
        self.quota_category = quota_category
        self.fallback_eligible = fallback_eligible


def _normalize_model_id(name: str | None) -> str:
    if not name:
        return ""
    cleaned = str(name).strip().lower()
    return cleaned.removeprefix("models/")


def classify_gemini_quota_error(
    exc: genai_errors.APIError,
    *,
    primary_model: str,
) -> tuple[bool, str]:
    """Distinguish model-specific quota exhaustion from project-wide, billing, or generic 429 errors."""
    raw_details = getattr(exc, "details", None)
    error_obj: dict[str, Any] = {}
    if isinstance(raw_details, dict):
        nested = raw_details.get("error")
        error_obj = nested if isinstance(nested, dict) else raw_details

    message_text = str(error_obj.get("message") or getattr(exc, "message", "") or exc).lower()
    detail_blocks = error_obj.get("details")
    violations: list[dict[str, Any]] = []
    if isinstance(detail_blocks, list):
        for block in detail_blocks:
            if isinstance(block, dict) and isinstance(block.get("violations"), list):
                for item in block["violations"]:
                    if isinstance(item, dict):
                        violations.append(item)

    # Specific billing/account/project disqualifiers; do NOT reject Google's standard
    # Free-Tier boilerplate ("please check your plan and billing details").
    disqualifiers = (
        "billing account",
        "billing is not enabled",
        "billing not enabled",
        "enable billing",
        "billing disabled",
        "billing issue",
        "account suspended",
        "project-wide",
        "project quota",
        "api key",
        "permission denied",
        "disabled",
        "suspended",
    )
    if any(token in message_text for token in disqualifiers):
        return False, "project_or_billing_restriction"

    normalized_target = _normalize_model_id(primary_model)
    has_model_scope = False
    has_project_only_scope = False
    combined_violation_parts = [message_text]

    for v in violations:
        qid = str(v.get("quotaId") or "")
        qmetric = str(v.get("quotaMetric") or "")
        qdesc = str(v.get("description") or "")
        qdims = v.get("quotaDimensions") if isinstance(v.get("quotaDimensions"), dict) else {}
        combined_violation_parts.extend([qid.lower(), qmetric.lower(), qdesc.lower()])

        if any(token in qdesc.lower() or token in qid.lower() for token in ("billing", "project-wide")):
            return False, "project_or_billing_restriction"

        dim_model = _normalize_model_id(qdims.get("model"))
        if dim_model:
            if not normalized_target or dim_model == normalized_target:
                has_model_scope = True
        elif "permodel" in qid.lower():
            has_model_scope = True
        elif "perproject" in qid.lower():
            has_project_only_scope = True

    combined_text = " ".join(combined_violation_parts)
    if has_project_only_scope and not has_model_scope:
        return False, "project_wide_quota_exhausted"

    if has_model_scope:
        if any(tok in combined_text for tok in ("perday", "requests per day", "rpd")):
            return True, "model_daily_quota_exhausted"
        if any(tok in combined_text for tok in ("token", "tpm")):
            return True, "model_tpm_exhausted"
        if any(tok in combined_text for tok in ("perminute", "requests per minute", "rpm")):
            return True, "model_rpm_exhausted"
        return True, "model_quota_exhausted"

    return False, "non_model_specific_rate_limit"


class AIProviderAdapter(Protocol):
    """Protocol abstracting model inference for clean testability."""

    def generate_turn(
        self,
        *,
        system_instruction: str,
        contents: list[Any],
    ) -> AIProviderTurnResult:
        """Execute one bounded inference turn against the configured provider."""


def _pydantic_schema_to_gemini_parameters(schema_dict: dict[str, Any]) -> dict[str, Any]:
    """Strip Pydantic JSON-Schema fields unsupported by Gemini FunctionDeclaration."""
    cleaned: dict[str, Any] = {}
    defs = schema_dict.get("$defs", {})

    def _clean(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                ref_name = node["$ref"].rsplit("/", 1)[-1]
                if ref_name in defs:
                    return _clean(defs[ref_name])
            out: dict[str, Any] = {}
            if "anyOf" in node:
                non_null = [branch for branch in node["anyOf"] if branch.get("type") != "null"]
                if len(non_null) == 1:
                    return _clean(non_null[0])
            for k, v in node.items():
                if k in {"$defs", "title", "additionalProperties", "default"}:
                    continue
                out[k] = _clean(v)
            return out
        if isinstance(node, list):
            return [_clean(item) for item in node]
        return node

    cleaned = _clean(schema_dict)
    if "type" not in cleaned:
        cleaned["type"] = "object"
    return cleaned


def build_gemini_tool_declarations() -> list[genai_types.Tool]:
    """Convert allow-listed backend retrieval tools into Gemini function declarations."""
    declarations = [
        genai_types.FunctionDeclaration(
            name=tool.name,
            description=tool.description,
            parameters_json_schema=_pydantic_schema_to_gemini_parameters(
                tool.args_model.model_json_schema()
            ),
        )
        for tool in ALLOWED_TOOLS.values()
    ]
    return [genai_types.Tool(function_declarations=declarations)]


class GeminiProviderAdapter:
    """Direct Google Gemini API adapter using official google-genai SDK."""

    def __init__(self, settings: Settings) -> None:
        if not settings.is_ai_provider_configured():
            raise AppException(
                status_code=503,
                code="AI_PROVIDER_NOT_CONFIGURED",
                message=(
                    "The AI assistant is unavailable because the AI provider API key is not configured."
                ),
            )
        api_key = settings.ai_api_key.get_secret_value().strip()  # type: ignore[union-attr]
        timeout_ms = int(settings.ai_timeout_seconds * 1000)
        self._model = settings.ai_model
        self._max_output_tokens = settings.ai_max_output_tokens
        self._thinking_level = settings.ai_thinking_level
        self._tools = build_gemini_tool_declarations()
        self._client = genai.Client(
            api_key=api_key,
            http_options=genai_types.HttpOptions(timeout=timeout_ms),
        )

    def build_generate_config(
        self,
        *,
        system_instruction: str | None = None,
        use_tools: bool = True,
        temperature: float = 0.1,
        response_mime_type: str | None = None,
        response_schema: Any = None,
    ) -> genai_types.GenerateContentConfig:
        """Build a validated GenerateContentConfig with supported Gemini thinking_level."""
        config_kwargs: dict[str, Any] = {
            "temperature": temperature,
            "max_output_tokens": self._max_output_tokens,
        }
        if system_instruction is not None:
            config_kwargs["system_instruction"] = system_instruction
        if use_tools:
            config_kwargs["tools"] = self._tools
        if response_mime_type is not None:
            config_kwargs["response_mime_type"] = response_mime_type
        if response_schema is not None:
            config_kwargs["response_schema"] = response_schema
        if self._thinking_level is not None:
            config_kwargs["thinking_config"] = genai_types.ThinkingConfig(
                thinking_level=genai_types.ThinkingLevel(self._thinking_level)
            )
        return genai_types.GenerateContentConfig(**config_kwargs)

    supports_model_override: bool = True

    def generate_turn(
        self,
        *,
        system_instruction: str,
        contents: list[Any],
        model_override: str | None = None,
    ) -> AIProviderTurnResult:
        """Execute a single Gemini generate_content call with strict error handling."""
        target_model = model_override or self._model
        try:
            config = self.build_generate_config(
                system_instruction=system_instruction,
                use_tools=True,
                temperature=0.1,
            )
            response = self._client.models.generate_content(
                model=target_model,
                contents=contents,
                config=config,
            )
        except (TimeoutError, httpx.TimeoutException) as exc:
            logger.warning("AI provider timed out (model=%s): %s", target_model, type(exc).__name__)
            raise AppException(
                status_code=504,
                code="AI_PROVIDER_TIMEOUT",
                message="The AI provider did not respond within the configured timeout.",
            ) from exc
        except genai_errors.APIError as exc:
            status = getattr(exc, "code", None)
            logger.warning(
                "AI provider API error (model=%s, status=%s): %s",
                target_model,
                status,
                type(exc).__name__,
            )
            if status == 429:
                fallback_eligible, quota_category = classify_gemini_quota_error(
                    exc,
                    primary_model=target_model,
                )
                raise ModelQuotaExhaustedError(
                    quota_category=quota_category,
                    fallback_eligible=fallback_eligible,
                ) from exc
            if status in {408, 504}:
                raise AppException(
                    status_code=504,
                    code="AI_PROVIDER_TIMEOUT",
                    message="The AI provider timed out while processing the request.",
                ) from exc
            if status == 503:
                raise AppException(
                    status_code=503,
                    code="AI_PROVIDER_UNAVAILABLE",
                    message="The configured AI model is temporarily unavailable due to upstream demand.",
                ) from exc
            raise AppException(
                status_code=502,
                code="AI_PROVIDER_ERROR",
                message="The AI provider returned an upstream error.",
            ) from exc
        except Exception as exc:
            logger.error("Unexpected AI provider failure: %s", type(exc).__name__)
            raise AppException(
                status_code=502,
                code="AI_PROVIDER_ERROR",
                message="The AI provider failed to process the request.",
            ) from exc

        candidates = getattr(response, "candidates", None) or []
        if not candidates or getattr(candidates[0], "content", None) is None:
            raise AppException(
                status_code=502,
                code="AI_PROVIDER_INVALID_RESPONSE",
                message="The AI provider returned an empty or invalid response.",
            )

        content = candidates[0].content
        parts = getattr(content, "parts", None) or []
        tool_calls: list[ProviderToolCall] = []
        text_chunks: list[str] = []

        for part in parts:
            fc = getattr(part, "function_call", None)
            if fc is not None and getattr(fc, "name", None):
                args = getattr(fc, "args", None) or {}
                if not isinstance(args, dict):
                    raise AppException(
                        status_code=502,
                        code="AI_PROVIDER_INVALID_RESPONSE",
                        message="The AI provider returned malformed tool arguments.",
                    )
                tool_calls.append(
                    ProviderToolCall(
                        call_id=getattr(fc, "id", None),
                        name=str(fc.name),
                        arguments=dict(args),
                    )
                )
            elif getattr(part, "text", None):
                text_chunks.append(str(part.text))

        joined_text = "\n".join(text_chunks).strip() if text_chunks else None
        if not tool_calls and not joined_text:
            raise AppException(
                status_code=502,
                code="AI_PROVIDER_INVALID_RESPONSE",
                message="The AI provider returned neither tool calls nor a response message.",
            )

        return AIProviderTurnResult(
            text=joined_text,
            tool_calls=tool_calls,
            raw_model_content=content,
        )


def build_ai_provider(settings: Settings) -> AIProviderAdapter:
    """Instantiate the configured AI provider or fail closed with 503."""
    if not settings.is_ai_provider_configured():
        raise AppException(
            status_code=503,
            code="AI_PROVIDER_NOT_CONFIGURED",
            message=(
                "The AI assistant is unavailable because AI provider credentials are not configured."
            ),
        )
    if settings.ai_provider == "gemini":
        return GeminiProviderAdapter(settings)
    raise AppException(
        status_code=503,
        code="AI_PROVIDER_NOT_CONFIGURED",
        message=f"Unsupported AI provider '{settings.ai_provider}'.",
    )
