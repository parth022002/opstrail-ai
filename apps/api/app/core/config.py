from __future__ import annotations

import ipaddress
from urllib.parse import urlparse

from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_ONLY_OLLAMA_HOSTS = {"localhost", "127.0.0.1", "::1", "host.docker.internal", "ollama"}
ALLOWED_ZERO_COST_AI_PROVIDERS = {"ollama", "deterministic"}
ALLOWED_HYBRID_AI_PROVIDERS = {"ollama", "groq", "openrouter", "gemini", "deterministic"}
ALLOWED_BYOK_CLOUD_HOSTS = {
    "groq": {"api.groq.com"},
    "openrouter": {"openrouter.ai"},
    "gemini": {"generativelanguage.googleapis.com"},
}


def validate_local_ollama_url(url: str) -> str:
    """Validate that an Ollama endpoint resolves strictly to loopback or Docker local gateway."""
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError(f"Invalid OLLAMA_BASE_URL: {url!r}")
    host = parsed.hostname.lower().strip("[]")
    if host in LOCAL_ONLY_OLLAMA_HOSTS:
        return url.strip().rstrip("/")
    try:
        addr = ipaddress.ip_address(host)
        if addr.is_loopback:
            return url.strip().rstrip("/")
    except ValueError:
        pass
    raise ValueError(
        f"Zero-Cost Cost Guard blocked non-local OLLAMA_BASE_URL host '{host}'. "
        "Only local loopback or Docker host-gateway endpoints are permitted."
    )


def validate_byok_cloud_url(provider: str, url: str) -> str:
    """Validate explicit HTTPS allowlisted base URL for BYOK cloud providers (anti-SSRF)."""
    parsed = urlparse((url or "").strip())
    host = (parsed.hostname or "").lower().strip("[]")
    allowed = ALLOWED_BYOK_CLOUD_HOSTS.get(provider, set())
    if parsed.scheme != "https" or host not in allowed:
        raise ValueError(
            f"Blocked untrusted base URL '{url}' for provider '{provider}'. Allowed hosts: {sorted(allowed)}."
        )
    return url.strip().rstrip("/")


def validate_ollama_url_for_mode(url: str, *, cost_mode: str, allow_cloud: bool) -> str:
    """Allow loopback Ollama always; allow explicit HTTPS remote Ollama only in hybrid_byok mode."""
    try:
        return validate_local_ollama_url(url)
    except ValueError:
        if cost_mode.lower().strip() == "hybrid_byok" and allow_cloud:
            parsed = urlparse((url or "").strip())
            if parsed.scheme == "https" and parsed.hostname:
                return url.strip().rstrip("/")
        raise


def normalize_database_url(url: str) -> str:
    """Ensure PostgreSQL URLs pasted from Neon/Render use the installed psycopg v3 driver."""
    raw = (url or "").strip()
    if raw.startswith("postgres://"):
        return "postgresql+psycopg://" + raw[len("postgres://") :]
    if raw.startswith("postgresql://"):
        return "postgresql+psycopg://" + raw[len("postgresql://") :]
    return raw


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../../.env"), env_file_encoding="utf-8", extra="ignore")

    APP_ENV: str = "development"
    APP_NAME: str = "OpsTrail AI API"
    API_V1_PREFIX: str = "/api/v1"
    APP_VERSION: str = "0.4.0"
    ANALYTICS_VERSION: str = "1.0.0"
    METRIC_VERSION: str = "1.0.0"

    # Zero-Cost Cost Guard defaults (fail-closed; explicit hybrid_byok opt-in required for cloud APIs)
    COST_MODE: str = "zero_cost"  # zero_cost | hybrid_byok
    ALLOW_PAID_PROVIDERS: bool = False
    ALLOW_CLOUD_LLM: bool = False
    ALLOW_EXTERNAL_TELEMETRY: bool = False

    # Auth & signing
    AUTH_MODE: str = "dev_token"  # dev_token | dev_session | oidc_jwks
    DEV_AUTH_TOKEN: str = "local-dev-token"
    SESSION_SECRET_KEY: str = "local-only-session-secret-change-in-prod"
    SESSION_COOKIE_NAME: str = "opstrail_session"
    CASE_ID_HMAC_KEY: str = "local-only-change-this-key"
    DOWNLOAD_SIGNING_KEY: str = "local-only-download-signing-key"
    OIDC_JWKS_URL: str | None = None
    OIDC_ISSUER: str | None = None
    OIDC_AUDIENCE: str | None = None

    # Database & async jobs
    DATABASE_URL: str = "sqlite:///./opstrail_local.db"
    DIRECT_DATABASE_URL: str | None = None
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"
    JOB_EXECUTION_MODE: str = "auto"  # auto | celery | inline
    STALE_RUN_TIMEOUT_SECONDS: int = 900

    # Storage & quotas (local private filesystem default outside web root)
    STORAGE_BACKEND: str = "local"  # local | s3
    STORAGE_ROOT: str = "./.local-data"
    MAX_UPLOAD_BYTES: int = 50 * 1024 * 1024
    MAX_UPLOAD_ROWS: int = 250_000
    MAX_UPLOAD_COLUMNS: int = 120
    MAX_FIELD_LENGTH: int = 10_000
    MAX_WORKSPACE_STORAGE_BYTES: int = 250 * 1024 * 1024
    ALLOWED_UPLOAD_EXTENSIONS: str = (
        ".csv,.tsv,.txt,.log,.xlsx,.xes,.xml,.json,.jsonl,.ndjson,.parquet,.yaml,.yml,.gz"
    )
    CORS_ORIGINS: str = "http://localhost:4200,http://127.0.0.1:4200"
    CORS_ORIGIN_REGEX: str | None = None

    # Analytics thresholds
    MIN_INVESTIGATION_SAMPLE_N: int = 30
    EXPORT_TTL_HOURS: int = 168  # 7 days

    # P1 Gated capabilities & kill switches (MUST remain False until gates pass)
    FEATURE_DELAY_RISK: bool = False
    FEATURE_SCENARIO_SIMULATION: bool = False
    FEATURE_AI_ANALYST: bool = False
    FEATURE_CONFORMANCE: bool = False
    KILL_SWITCH_UPLOADS: bool = False
    KILL_SWITCH_EXPORTS: bool = False
    KILL_SWITCH_AI: bool = False

    # Zero-Cost Local AI default (Ollama loopback) + opt-in BYOK cloud providers
    AI_ENABLED: bool = False
    AI_PROVIDER: str = "ollama"  # ollama | groq | openrouter | gemini | deterministic
    AI_FALLBACK_ORDER: str = ""  # Optional comma-separated order in hybrid_byok mode only (e.g. groq,openrouter,gemini)
    OLLAMA_BASE_URL: str = "http://localhost:11434/v1"
    OLLAMA_MODEL: str = "qwen3:4b"
    OLLAMA_TIMEOUT_SECONDS: int = 90
    LLM_TIMEOUT_SECONDS: int = 45

    # Opt-in BYOK cloud free-tier / developer API keys (loaded only from env/.env; NEVER hardcoded)
    GROQ_API_KEY: str | None = None
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GROQ_MODEL: str = "openai/gpt-oss-20b"

    OPENROUTER_API_KEY: str | None = None
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_MODEL: str = "nvidia/nemotron-3.5-lightning:free"
    OPENROUTER_SITE_URL: str = "https://opstrail-ai.vercel.app"
    OPENROUTER_APP_NAME: str = "OpsTrail AI POC"

    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    # Local OpenTelemetry tracing (zero external export by default)
    OTEL_ENABLED: bool = True
    OTEL_EXPORTER: str = "file"  # file | console | memory | off
    OTEL_LOCAL_TRACE_FILE: str = "traces/otel-spans.jsonl"

    # Rate limits & request bounds
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_RPM: int = 60
    MAX_JSON_BODY_BYTES: int = 2 * 1024 * 1024

    # Optional future S3-compatible storage (not provisioned by default)
    S3_BUCKET: str | None = None
    S3_ENDPOINT_URL: str | None = None
    S3_REGION: str = "auto"
    S3_ACCESS_KEY_ID: str | None = None
    S3_SECRET_ACCESS_KEY: str | None = None

    @property
    def allowed_extensions(self) -> set[str]:
        return {x.strip().lower() for x in self.ALLOWED_UPLOAD_EXTENSIONS.split(",") if x.strip()}

    @property
    def cors_origins(self) -> list[str]:
        return [x.strip() for x in self.CORS_ORIGINS.split(",") if x.strip()]

    @property
    def sqlalchemy_database_url(self) -> str:
        return normalize_database_url(self.DATABASE_URL)

    @property
    def sqlalchemy_direct_database_url(self) -> str:
        return normalize_database_url(self.DIRECT_DATABASE_URL or self.DATABASE_URL)

    @property
    def ai_is_enabled(self) -> bool:
        return (self.AI_ENABLED or self.FEATURE_AI_ANALYST) and not self.KILL_SWITCH_AI

    @property
    def fallback_chain(self) -> list[str]:
        if self.COST_MODE.lower() != "hybrid_byok" or not self.ALLOW_CLOUD_LLM:
            return []
        return [x.strip().lower() for x in self.AI_FALLBACK_ORDER.split(",") if x.strip()]

    def configured_cloud_providers(self) -> list[str]:
        configured: list[str] = []
        if self.GROQ_API_KEY:
            configured.append("groq")
        if self.OPENROUTER_API_KEY:
            configured.append("openrouter")
        if self.GEMINI_API_KEY:
            configured.append("gemini")
        return configured

    def enforce_cost_guard(self) -> None:
        """Fail closed whenever cost-mode / provider / SSRF guardrails are violated."""
        mode = self.COST_MODE.lower().strip()
        if mode not in {"zero_cost", "hybrid_byok"}:
            raise ValueError(f"Unsupported COST_MODE '{self.COST_MODE}'. Must be 'zero_cost' or 'hybrid_byok'.")

        if self.ALLOW_EXTERNAL_TELEMETRY:
            raise ValueError("ALLOW_EXTERNAL_TELEMETRY=true is forbidden by OpsTrail telemetry guard.")

        provider = self.AI_PROVIDER.lower().strip()
        if mode == "zero_cost":
            if self.ALLOW_PAID_PROVIDERS:
                raise ValueError("ALLOW_PAID_PROVIDERS=true is forbidden in zero_cost mode.")
            if self.ALLOW_CLOUD_LLM:
                raise ValueError("ALLOW_CLOUD_LLM=true is forbidden in zero_cost mode.")
            if provider not in ALLOWED_ZERO_COST_AI_PROVIDERS:
                raise ValueError(
                    f"AI_PROVIDER '{self.AI_PROVIDER}' blocked by Cost Guard. Allowed: {sorted(ALLOWED_ZERO_COST_AI_PROVIDERS)}."
                )
            validate_local_ollama_url(self.OLLAMA_BASE_URL)
            return

        # hybrid_byok opt-in mode validation
        if not self.ALLOW_CLOUD_LLM and provider not in ALLOWED_ZERO_COST_AI_PROVIDERS:
            raise ValueError(
                f"AI_PROVIDER '{self.AI_PROVIDER}' requires ALLOW_CLOUD_LLM=true in hybrid_byok mode."
            )
        if provider not in ALLOWED_HYBRID_AI_PROVIDERS:
            raise ValueError(
                f"Unsupported AI_PROVIDER '{self.AI_PROVIDER}'. Allowed: {sorted(ALLOWED_HYBRID_AI_PROVIDERS)}."
            )
        validate_ollama_url_for_mode(
            self.OLLAMA_BASE_URL,
            cost_mode=self.COST_MODE,
            allow_cloud=self.ALLOW_CLOUD_LLM,
        )
        validate_byok_cloud_url("groq", self.GROQ_BASE_URL)
        validate_byok_cloud_url("openrouter", self.OPENROUTER_BASE_URL)

    def cost_guard_status(self) -> dict:
        is_zero = self.COST_MODE.lower() == "zero_cost"
        notice = (
            "Local AI is optional. Analytics work without it. No cloud model is used."
            if is_zero
            else "Hybrid BYOK mode active: configured external LLM endpoints receive only verified, redacted aggregate tool outputs."
        )
        return {
            "cost_mode": self.COST_MODE,
            "allow_paid_providers": self.ALLOW_PAID_PROVIDERS,
            "allow_cloud_llm": self.ALLOW_CLOUD_LLM,
            "allow_external_telemetry": self.ALLOW_EXTERNAL_TELEMETRY,
            "ai_enabled": self.ai_is_enabled,
            "ai_provider": self.AI_PROVIDER,
            "ai_fallback_order": self.fallback_chain,
            "configured_byok_providers": self.configured_cloud_providers(),
            "provider_models": {
                "groq": self.GROQ_MODEL,
                "openrouter": self.OPENROUTER_MODEL,
                "gemini": self.GEMINI_MODEL,
                "ollama": self.OLLAMA_MODEL,
                "deterministic": "tool-synthesizer-v1",
            },
            "ollama_base_url": self.OLLAMA_BASE_URL,
            "ollama_model": self.OLLAMA_MODEL,
            "otel_exporter": self.OTEL_EXPORTER if self.OTEL_ENABLED else "off",
            "storage_backend": self.STORAGE_BACKEND,
            "notice": notice,
        }


settings = Settings()
settings.enforce_cost_guard()

if settings.APP_ENV.lower() == "production" and settings.AUTH_MODE in {"dev_token", "dev_session"}:
    raise RuntimeError(
        "Development authentication is forbidden in production. Configure AUTH_MODE=oidc_jwks."
    )
if settings.APP_ENV.lower() == "production" and settings.CASE_ID_HMAC_KEY.startswith("local-only"):
    raise RuntimeError("Set a unique CASE_ID_HMAC_KEY before production.")
if settings.APP_ENV.lower() == "production" and settings.SESSION_SECRET_KEY.startswith("local-only"):
    raise RuntimeError("Set a unique SESSION_SECRET_KEY before production.")
