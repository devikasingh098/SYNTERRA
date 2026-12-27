"""Health and readiness API response schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class DatabaseHealth(BaseModel):
    """DuckDB engine diagnostic status."""

    connected: bool
    engine_version: str
    storage_mode: Literal["in_memory", "file_backed"]


class PrivacyPolicyStatus(BaseModel):
    """Runtime privacy guard configuration status."""

    small_cell_suppression_active: bool
    min_cell_size: int = Field(ge=10)
    pseudonymization_algorithm: str = "HMAC-SHA256"


class HealthResponse(BaseModel):
    """Structured health-check payload returned by backend endpoints."""

    status: Literal["healthy", "degraded"]
    service: str
    version: str
    environment: str
    timestamp: datetime
    uptime_seconds: float = Field(ge=0.0)
    database: DatabaseHealth
    privacy: PrivacyPolicyStatus
