from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BASE_DIR.parent


class Settings(BaseSettings):
    """Typed application configuration loaded from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(BASE_DIR / ".env")),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "SupplyChainIQ API"
    app_version: str = "0.2.0"
    environment: str = "development"
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = (
        "postgresql+psycopg://supplychainiq:change_me_local_dev_only@localhost:5432/supplychainiq"
    )

    jwt_secret_key: str = "replace-with-a-secure-random-secret-min-32-chars"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    ml_artifacts_dir: str = str(ROOT_DIR / "ml" / "artifacts")
    data_gold_dir: str = str(ROOT_DIR / "data" / "gold")

    aws_region: str = "us-east-1"
    bedrock_model_id: str = ""

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: float = 30.0
    copilot_max_history_messages: int = 8
    copilot_max_context_chars: int = 12000

    auth_rate_limit_per_minute: int = 30
    enable_dev_copilot_mode: bool = False

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, value: str) -> str:
        allowed = {"development", "staging", "production", "test"}
        normalized = value.strip().lower()
        if normalized not in allowed:
            raise ValueError(f"ENVIRONMENT must be one of {sorted(allowed)}")
        return normalized

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_bedrock_configured(self) -> bool:
        return bool(self.bedrock_model_id.strip())

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def ml_artifacts_path(self) -> Path:
        p = Path(self.ml_artifacts_dir)
        return p if p.is_absolute() else (ROOT_DIR / p).resolve()

    @property
    def data_gold_path(self) -> Path:
        p = Path(self.data_gold_dir)
        return p if p.is_absolute() else (ROOT_DIR / p).resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
