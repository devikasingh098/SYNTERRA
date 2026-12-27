"""Application configuration for SYNTERRA."""

from functools import lru_cache
from typing import List, Optional

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed environment settings for the SYNTERRA backend."""

    model_config = SettingsConfigDict(
        env_prefix="SYNTERRA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = Field(default="development", description="Runtime environment name")
    app_name: str = Field(default="SYNTERRA", description="Application identifier")
    app_version: str = Field(default="0.1.0", description="Backend API version")
    api_prefix: str = Field(default="/api/v1", description="API route prefix")
    host: str = Field(default="127.0.0.1", description="Server bind host")
    port: int = Field(default=8000, ge=1, le=65535, description="Server bind port")
    log_level: str = Field(default="INFO", description="Logging verbosity")
    duckdb_path: str = Field(
        default=":memory:",
        description="Path to DuckDB database file or ':memory:'",
    )
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        description="Comma-separated list of allowed CORS origins",
    )
    privacy_min_cell_size: int = Field(
        default=10,
        ge=10,
        description="Minimum un-suppressed aggregate cell size enforced across research outputs",
    )
    pseudonym_salt: str = Field(
        default="dev-local-ephemeral-salt-change-me",
        min_length=8,
        description="Keyed salt used for deterministic patient pseudonymization",
    )
    admin_api_key: Optional[str] = Field(
        default=None,
        description="Required X-Admin-Key secret protecting ingestion/admin routes in staging/production",
    )

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        """Ensure log level is a standard Python logging level."""
        normalized = value.strip().upper()
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if normalized not in allowed:
            raise ValueError(f"Unsupported log level '{value}'. Must be one of {sorted(allowed)}.")
        return normalized

    @field_validator("env")
    @classmethod
    def validate_env(cls, value: str) -> str:
        """Ensure runtime environment is recognized."""
        normalized = value.strip().lower()
        allowed = {"development", "test", "staging", "production"}
        if normalized not in allowed:
            raise ValueError(f"Unsupported environment '{value}'. Must be one of {sorted(allowed)}.")
        return normalized

    @model_validator(mode="after")
    def validate_production_secret(self) -> "Settings":
        """Reject placeholder dev salt in staging/production environments."""
        if self.env in {"staging", "production"} and self.pseudonym_salt == "dev-local-ephemeral-salt-change-me":
            raise ValueError("SYNTERRA_PSEUDONYM_SALT must be overridden with a secret key in staging/production.")
        return self

    @property
    def cors_origin_list(self) -> List[str]:
        """Return parsed list of CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
