from __future__ import annotations

import base64
import hashlib
from functools import lru_cache

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Autonomous AI SaaS"
    environment: str = "development"
    public_base_url: str = "http://localhost"

    secret_key: SecretStr = Field(default=SecretStr("dev-secret-change-before-production"))
    fernet_key: SecretStr | None = None
    jwt_issuer: str = "autonomous-ai-saas"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 14

    database_url: str = "postgresql+asyncpg://app:app_password@localhost:5432/ai_saas"
    sync_database_url: str = "postgresql+psycopg://app:app_password@localhost:5432/ai_saas"
    redis_url: str = "redis://localhost:6379/0"

    cors_origins: list[str] = ["http://localhost", "http://localhost:8000"]
    rate_limit_per_minute: int = 180
    csrf_cookie_name: str = "csrf_token"
    access_cookie_name: str = "access_token"

    vector_dimensions: int = 128

    llm_provider: str = "local"
    llm_api_base: str = "https://api.openai.com/v1"
    llm_api_key: SecretStr | None = None
    llm_model: str = "local-reasoner"

    default_admin_email: str = "admin@example.com"
    default_admin_password: SecretStr = Field(default=SecretStr("ChangeMe123!"))
    log_level: str = "INFO"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def derived_fernet_key(self) -> bytes:
        configured = self.fernet_key.get_secret_value() if self.fernet_key else ""
        if configured:
            return configured.encode()
        digest = hashlib.sha256(self.secret_key.get_secret_value().encode()).digest()
        return base64.urlsafe_b64encode(digest)

    def assert_production_ready(self) -> None:
        if not self.is_production:
            return
        weak_values = {"dev-secret-change-before-production", "replace-with-a-64-character-random-secret"}
        if self.secret_key.get_secret_value() in weak_values:
            raise RuntimeError("SECRET_KEY must be changed before running in production.")
        if self.default_admin_password.get_secret_value() == "ChangeMe123!":
            raise RuntimeError("DEFAULT_ADMIN_PASSWORD must be changed before production bootstrap.")


@lru_cache
def get_settings() -> Settings:
    return Settings()

