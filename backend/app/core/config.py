"""Centralized application configuration loaded from environment variables."""

from functools import lru_cache
import json
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATASET_ZIP_RELATIVE = Path("..") / "Dataset" / "Arogyaone_Final_Dataset.zip"
VALID_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
VALID_AI_THINKING_LEVELS = {"MINIMAL", "LOW", "MEDIUM", "HIGH", "XHIGH"}


class Settings(BaseSettings):
    """Application settings managed via environment variables or defaults."""

    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = Field(default="Arogyaone API", description="Public API title")
    app_version: str = Field(default="0.1.0", description="Semantic API version")
    environment: Literal["development", "staging", "production", "test"] = Field(
        default="development",
        description="Runtime deployment environment",
    )
    debug: bool = Field(default=False, description="Enable debug behavior")
    api_v1_prefix: str = Field(
        default="/api/v1",
        description="URL prefix for v1 API endpoints",
    )
    cors_origins: str | list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        description="Allowed CORS origins (comma-separated string or JSON list)",
    )
    log_level: str = Field(default="INFO", description="Root application log level")

    # Database configuration (loaded securely from environment / .env)
    database_url: SecretStr | None = Field(
        default=None,
        description="PostgreSQL connection URL (Supabase Session Pooler)",
    )
    db_pool_size: int = Field(default=3, ge=1, le=20)
    db_max_overflow: int = Field(default=2, ge=0, le=20)
    db_pool_timeout: int = Field(default=30, ge=1, le=120)
    db_pool_recycle: int = Field(default=300, ge=30, le=3600)
    db_connect_timeout: int = Field(default=10, ge=1, le=60)
    db_ssl_mode: str = Field(default="require")

    # Centralized search and dataset ingestion settings (MED-01 remediation)
    search_min_fuzzy_query_length: int = Field(
        default=3,
        ge=1,
        le=20,
        description="Minimum normalized query length before pg_trgm fuzzy matching activates",
    )
    search_similarity_threshold: float = Field(
        default=0.30,
        gt=0.0,
        le=1.0,
        description="PostgreSQL pg_trgm.similarity_threshold for fuzzy search",
    )
    search_word_similarity_threshold: float = Field(
        default=0.48,
        gt=0.0,
        le=1.0,
        description="PostgreSQL pg_trgm.word_similarity_threshold for multi-word fuzzy search",
    )
    suggestion_min_query_length: int = Field(
        default=2,
        ge=1,
        le=20,
        description="Minimum query length required before returning search suggestions",
    )
    dataset_zip_path: Path | None = Field(
        default=None,
        description="Optional path override for Arogyaone dataset ZIP archive",
    )
    workspace_token_ttl_days: int = Field(
        default=90,
        ge=1,
        le=365,
        description="Expiration window in days for anonymous workspace ownership tokens",
    )
    clinical_governance_enabled: bool = Field(
        default=False,
        description="Server-side gate keeping clinical management mutations disabled until verified auth is configured",
    )

    # Medical report OCR/PDF extraction configuration (Phase 1)
    reports_max_upload_bytes: int = Field(
        default=10 * 1024 * 1024,
        ge=1024,
        le=50 * 1024 * 1024,
        description="Maximum allowed medical report upload size in bytes (10 MB default)",
    )
    reports_max_pdf_pages: int = Field(
        default=50,
        ge=1,
        le=200,
        description="Maximum allowed page count for uploaded PDF reports",
    )
    reports_low_confidence_threshold: float = Field(
        default=0.65,
        ge=0.0,
        le=1.0,
        description="OCR confidence threshold below which LOW_CONFIDENCE warning is emitted",
    )
    reports_ocr_render_scale: float = Field(
        default=2.0,
        ge=1.0,
        le=4.0,
        description="Render scale multiplier for pypdfium2 scanned-page rasterization",
    )
    reports_require_workspace_token: bool = Field(
        default=False,
        description="Require X-Workspace-Token header on medical report extraction endpoints",
    )
    workspace_token: SecretStr | None = Field(
        default=None,
        description="Optional workspace token enforced when reports_require_workspace_token is True",
    )

    # External Dynamic Clinical Data Providers (Phase 4 De-hardcoding)
    loinc_fhir_base_url: str | None = Field(
        default=None,
        description="Optional LOINC HL7 FHIR R4 base URL (e.g. https://fhir.loinc.org)",
    )
    loinc_fhir_username: str | None = Field(
        default=None,
        description="Optional LOINC FHIR HTTP Basic auth username",
    )
    loinc_fhir_password: SecretStr | None = Field(
        default=None,
        description="Optional LOINC FHIR HTTP Basic auth password (environment-configured)",
    )
    loinc_fhir_timeout_seconds: float = Field(
        default=10.0,
        ge=1.0,
        le=60.0,
        description="HTTP timeout in seconds for external LOINC FHIR terminology requests",
    )
    medipulse_ml_candidate_ranking_enabled: bool = Field(
        default=False,
        description="Feature flag enabling optional uncalibrated ML LOINC candidate-ranking fallback",
    )
    medipulse_clinical_mode: Literal["academic", "production"] = Field(
        default="production",
        description="Clinical operating mode ('academic' permits reviewed non-commercial sources only with attribution; 'production' enforces full commercial licensing)",
    )

    # Grounded AI provider & assistant configuration (Phase 8)
    assistant_enabled: bool = Field(
        default=True,
        description="Enable AI assistant boundary when AI credentials are also configured",
    )
    ai_provider: Literal["gemini"] = Field(
        default="gemini",
        description="Active AI provider adapter identifier",
    )
    ai_model: str = Field(
        default="gemini-helium",
        description="Target primary model identifier for the configured AI provider",
    )
    ai_fallback_enabled: bool = Field(
        default=True,
        description="Enable single-attempt request-level fallback on eligible primary model quota exhaustion",
    )
    ai_fallback_model: str | None = Field(
        default="gemini-3.5-flash-lite",
        description="Fallback model identifier used only when the primary model hits eligible quota exhaustion",
    )
    ai_api_key: SecretStr | None = Field(
        default=None,
        description="Secret AI provider API key (server-side only)",
    )
    ai_timeout_seconds: float = Field(default=60.0, ge=1.0, le=120.0)
    ai_max_input_chars: int = Field(default=1000, ge=50, le=4000)
    ai_max_output_tokens: int = Field(default=2048, ge=64, le=4096)
    ai_max_tool_rounds: int = Field(default=4, ge=1, le=8)
    ai_thinking_level: Literal["MINIMAL", "LOW", "MEDIUM", "HIGH", "XHIGH"] | None = Field(
        default="MINIMAL",
        description=(
            "Supported Gemini Helium thinking_level passed to ThinkingConfig "
            "(MINIMAL or LOW recommended for fast tool calling; thinking_budget is unsupported on Helium)"
        ),
    )

    # API rate limiting configuration (Phase 9B Step 1)
    rate_limit_enabled: bool = Field(
        default=True,
        description="Enable per-client IP sliding-window rate limiting middleware",
    )
    rate_limit_window_seconds: int = Field(
        default=60,
        ge=1,
        le=3600,
        description="Sliding window duration in seconds for API rate limiting",
    )
    rate_limit_default_per_window: int = Field(
        default=60,
        ge=1,
        le=10000,
        description="Maximum requests per window per client IP for standard public endpoints",
    )
    rate_limit_compute_per_window: int = Field(
        default=30,
        ge=1,
        le=5000,
        description="Maximum requests per window per client IP for compute/multi-query endpoints",
    )
    rate_limit_assistant_per_window: int = Field(
        default=10,
        ge=1,
        le=1000,
        description="Stricter maximum requests per window per client IP for POST /api/v1/assistant/chat",
    )
    rate_limit_max_tracked_clients: int = Field(
        default=10000,
        ge=10,
        le=200000,
        description="Upper bound on in-memory client IP buckets to prevent memory exhaustion",
    )
    rate_limit_trust_proxy_headers: bool = Field(
        default=False,
        description="Trust X-Forwarded-For only when deployed behind a verified reverse proxy (e.g. Render)",
    )
    rate_limit_trusted_proxy_hops: int = Field(
        default=1,
        ge=1,
        le=5,
        description="Number of trusted proxy hops appended from the right of X-Forwarded-For",
    )
    rate_limit_trusted_proxy_cidrs: str | list[str] = Field(
        default_factory=list,
        description=(
            "Optional comma-separated or JSON list of trusted proxy CIDRs. "
            "When non-empty, X-Forwarded-For is honored only if the direct TCP peer matches one of these CIDRs."
        ),
    )

    @field_validator("rate_limit_trusted_proxy_cidrs", mode="before")
    @classmethod
    def parse_trusted_proxy_cidrs(cls, value: str | list[str]) -> list[str]:
        """Parse comma-separated or JSON-encoded proxy CIDRs into a clean list."""
        if isinstance(value, list):
            return [str(entry).strip() for entry in value if str(entry).strip()]
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if not isinstance(parsed, list):
                    raise ValueError("RATE_LIMIT_TRUSTED_PROXY_CIDRS JSON value must be an array")
                return [str(entry).strip() for entry in parsed if str(entry).strip()]
            return [entry.strip() for entry in stripped.split(",") if entry.strip()]
        raise ValueError(
            "rate_limit_trusted_proxy_cidrs must be a list of strings or comma-separated string"
        )

    @field_validator("ai_fallback_model", mode="before")
    @classmethod
    def validate_ai_fallback_model(cls, value: str | None) -> str | None:
        """Normalize optional fallback model identifier, converting blank strings to None."""
        if value is None:
            return None
        cleaned = str(value).strip()
        return cleaned or None

    @field_validator("ai_thinking_level", mode="before")
    @classmethod
    def validate_ai_thinking_level(cls, value: str | None) -> str | None:
        """Normalize and validate optional Gemini thinking_level enum strings."""
        if value is None:
            return None
        cleaned = str(value).strip().upper()
        if not cleaned:
            return None
        if cleaned not in VALID_AI_THINKING_LEVELS:
            raise ValueError(
                f"ai_thinking_level must be one of {sorted(VALID_AI_THINKING_LEVELS)}"
            )
        return cleaned

    @field_validator("dataset_zip_path", mode="before")
    @classmethod
    def parse_optional_dataset_zip_path(cls, value: str | Path | None) -> Path | None:
        """Convert blank environment strings into None for optional dataset override."""
        if value is None:
            return None
        if isinstance(value, Path):
            return value
        cleaned = str(value).strip()
        return Path(cleaned) if cleaned else None

    @field_validator("api_v1_prefix")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        """Ensure API prefix starts with '/' and has no trailing slash."""
        cleaned = value.strip()
        if not cleaned.startswith("/"):
            raise ValueError("api_v1_prefix must start with '/'")
        return cleaned.rstrip("/") or "/api/v1"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        """Parse comma-separated or JSON-encoded CORS origins into a clean list."""
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if not isinstance(parsed, list):
                    raise ValueError("CORS_ORIGINS JSON value must be an array")
                return [str(origin).strip() for origin in parsed if str(origin).strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        raise ValueError("cors_origins must be a list of strings or comma-separated string")

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        """Normalize and validate the configured log level."""
        normalized = value.strip().upper()
        if normalized not in VALID_LOG_LEVELS:
            raise ValueError(f"log_level must be one of {sorted(VALID_LOG_LEVELS)}")
        return normalized

    def get_sqlalchemy_database_url(self) -> str:
        """Normalize DATABASE_URL to postgresql+psycopg with sslmode=require."""
        if self.database_url is None:
            raise RuntimeError("DATABASE_URL is not configured.")
        raw = self.database_url.get_secret_value().strip()
        if not raw:
            raise RuntimeError("DATABASE_URL is empty.")
        url_obj = make_url(raw)
        if url_obj.drivername in {"sqlite", "sqlite+pysqlite"}:
            if self.environment == "production":
                raise ValueError("SQLite DATABASE_URL is not permitted in production.")
            return url_obj.render_as_string(hide_password=False)
        if url_obj.drivername in {"postgres", "postgresql", "postgresql+psycopg2"}:
            url_obj = url_obj.set(drivername="postgresql+psycopg")
        elif url_obj.drivername != "postgresql+psycopg":
            raise ValueError("Unsupported database driver; expected PostgreSQL URL.")
        if "sslmode" not in url_obj.query:
            url_obj = url_obj.update_query_dict({"sslmode": self.db_ssl_mode})
        return url_obj.render_as_string(hide_password=False)

    def get_dataset_zip_path(self) -> Path:
        """Resolve configured dataset ZIP path or fall back to workspace-relative default."""
        target = self.dataset_zip_path or DEFAULT_DATASET_ZIP_RELATIVE
        if target.is_absolute():
            return target
        return (BACKEND_DIR / target).resolve()

    def is_ai_provider_configured(self) -> bool:
        """True only when assistant_enabled=True and a non-empty AI provider API key exists."""
        has_key = bool(self.ai_api_key and self.ai_api_key.get_secret_value().strip())
        return self.assistant_enabled and has_key


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
