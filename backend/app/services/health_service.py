"""Health check evaluation service."""

from datetime import datetime, timezone

from app.config import Settings
from app.database import DuckDBManager
from app.schemas.health import DatabaseHealth, HealthResponse, PrivacyPolicyStatus


class HealthService:
    """Computes live backend readiness across runtime, DuckDB, and privacy guards."""

    def __init__(self, settings: Settings, db_manager: DuckDBManager, start_time: float) -> None:
        self._settings = settings
        self._db_manager = db_manager
        self._start_time = start_time

    def get_health(self, now_monotonic: float) -> HealthResponse:
        """Probe DuckDB and return structured health telemetry."""
        db_info = self._db_manager.check_health()
        is_healthy = bool(db_info["connected"]) and self._settings.privacy_min_cell_size >= 10

        return HealthResponse(
            status="healthy" if is_healthy else "degraded",
            service=self._settings.app_name,
            version=self._settings.app_version,
            environment=self._settings.env,
            timestamp=datetime.now(timezone.utc),
            uptime_seconds=round(max(0.0, now_monotonic - self._start_time), 3),
            database=DatabaseHealth(
                connected=bool(db_info["connected"]),
                engine_version=str(db_info["engine_version"]),
                storage_mode=db_info["storage_mode"],
            ),
            privacy=PrivacyPolicyStatus(
                small_cell_suppression_active=self._settings.privacy_min_cell_size >= 10,
                min_cell_size=self._settings.privacy_min_cell_size,
            ),
        )
