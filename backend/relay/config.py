import os
from typing import Literal
from uuid import UUID

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", hide_input_in_errors=True)
    relay_env: Literal["development", "test", "production"] = "production"
    database_url: SecretStr
    enable_eval: bool = False
    web_origin: str = "http://127.0.0.1:5173"
    web_openings: bool = False
    ai_provider: Literal["openai", "local"] = "openai"
    ai_model: str = "gpt-5.4-mini"
    openai_api_key: SecretStr | None = None
    brand_rules: dict[str, dict[str, object]] = Field(default_factory=dict)
    tms_worker_enabled: bool = False
    tms_tenant_id: UUID | None = None
    tms_api_key: SecretStr | None = None
    tms_vault_hex: SecretStr | None = None
    db_timeout_seconds: int = Field(default=3, ge=1, le=10)

    @model_validator(mode="after")
    def validate_database(self) -> "Settings":
        if self.tms_worker_enabled:
            if (
                not self.tms_tenant_id
                or not self.tms_api_key
                or not self.tms_vault_hex
                or len(bytes.fromhex(self.tms_vault_hex.get_secret_value())) != 32
            ):
                raise ValueError(
                    "Sandbox worker requires scoped credentials and a 32-byte vault key"
                )
        url = make_url(self.database_url.get_secret_value())
        if url.drivername != "postgresql+psycopg" or not url.host or not url.database:
            raise ValueError("A PostgreSQL psycopg URL is required")
        if self.relay_env == "production" and (
            url.query.get("sslmode") != "verify-full"
            or not url.password
            or url.password == "replace_me"
        ):
            raise ValueError("Production requires credentials and verified TLS")
        if self.relay_env == "test" and not url.database.endswith("_test"):
            raise ValueError("Use a dedicated _test database")
        return self


class DevelopmentSettings(Settings):
    model_config = SettingsConfigDict(env_file=".env")


def load_settings() -> Settings:
    try:
        # Only an explicit development shell may load a local dotenv file.
        local = os.getenv("RELAY_ENV") == "development"
        if local:
            return DevelopmentSettings()
        return Settings()
    except Exception:
        raise RuntimeError("Invalid Relay environment configuration") from None
