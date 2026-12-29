"""Settings from the environment. Unsafe combinations stop startup (SEC-003, SEC-010)."""
from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROLES = ("ingest", "viewer", "analyst", "admin")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: Literal["production", "demo", "test"] = "production"
    database_url: str = ""  # required; no default so nothing connects by accident
    sentinel_api_tokens: SecretStr = SecretStr("")

    llm_provider: Literal["none", "anthropic", "openai_compatible", "simulator"] = "none"
    investigator_model: str = "claude-opus-5-6"
    skeptic_provider: Literal["", "none", "anthropic", "openai_compatible", "simulator"] = ""
    skeptic_model: str = ""
    llm_base_url: str = ""
    llm_api_key: SecretStr = SecretStr("")
    anthropic_api_key: SecretStr = SecretStr("")
    llm_timeout_seconds: float = 90.0
    llm_input_usd_per_mtok: float | None = None
    llm_output_usd_per_mtok: float | None = None

    provider_mode: Literal["live", "sim"] = "live"
    abuseipdb_api_key: SecretStr = SecretStr("")
    vulncheck_api_token: SecretStr = SecretStr("")
    nvd_api_key: SecretStr = SecretStr("")
    virustotal_api_key: SecretStr = SecretStr("")
    virustotal_terms_acknowledged: bool = False
    enable_nvd: bool = True
    enable_cisa_kev: bool = True
    simulate_vt_429: bool = False

    virustotal_per_minute: int = 4
    virustotal_per_day: int = 500
    abuseipdb_per_day: int = 1000
    vulncheck_per_minute: int = 1000
    nvd_per_30s: int | None = None

    policy_min_confidence: float = 0.85
    autoclose_profiles: str = ""  # approved routine-alert shapes (ADR-006); empty means nothing auto-closes
    worker_enabled: bool = True
    worker_concurrency: int = 2
    benchmark_enabled: bool = True  # off on a shared deployment: a run resets shared simulated state
    max_body_bytes: int = 262_144
    api_rate_per_minute: int = 240

    @model_validator(mode="after")
    def _safe_combinations(self):
        if self.app_env == "production":
            unsafe = []
            if self.provider_mode == "sim":
                unsafe.append("PROVIDER_MODE=sim")
            if "simulator" in (self.llm_provider, self.skeptic_provider):
                unsafe.append("LLM simulator")
            if self.simulate_vt_429:
                unsafe.append("SIMULATE_VT_429")
            if unsafe:
                raise ValueError(f"not allowed when APP_ENV=production: {', '.join(unsafe)}")
        if not 0.5 <= self.policy_min_confidence <= 1:
            raise ValueError("POLICY_MIN_CONFIDENCE must be between 0.5 and 1")
        return self

    def tokens(self) -> list[tuple[str, str, str]]:
        """Parse `name:role:token,...`. Raises on weak, placeholder or malformed entries."""
        entries = []
        for raw in filter(None, (p.strip() for p in self.sentinel_api_tokens.get_secret_value().split(","))):
            parts = raw.split(":", 2)
            if len(parts) != 3 or parts[1] not in ROLES or not parts[0]:
                raise ValueError("SENTINEL_API_TOKENS entries must be name:role:token")
            token = parts[2]
            lowered = token.lower()
            if len(token) < 32 or "replace" in lowered or "change" in lowered or len(set(token)) < 8:
                raise ValueError(f"token for '{parts[0]}' is too weak or is a placeholder (need 32+ random characters)")
            entries.append((parts[0], parts[1], token))
        if len({t for _, _, t in entries}) != len(entries):
            raise ValueError("API tokens must be unique")
        return entries


@lru_cache
def get_settings() -> Settings:
    return Settings()
