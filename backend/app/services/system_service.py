"""System overview service querying live DuckDB metadata tables."""

from typing import Dict, List

from app.config import Settings
from app.database import DuckDBManager
from app.pipeline.contracts import SYNTHETIC_DATASET_CONTRACTS
from app.schemas.system import (
    DatasetSlotStatus,
    IngestionRunSummary,
    SystemOverviewResponse,
)


class SystemService:
    """Reads authentic system state from DuckDB without fabricating clinical numbers."""

    def __init__(self, settings: Settings, db_manager: DuckDBManager) -> None:
        self._settings = settings
        self._db_manager = db_manager

    def get_overview(self) -> SystemOverviewResponse:
        """Fetch live dataset registry and ingestion run history from DuckDB."""
        registry_rows = self._db_manager.fetch_all(
            """
            SELECT dataset_name, expected_filename, row_count, last_ingested_at, status
            FROM dataset_registry
            ORDER BY dataset_name
            """
        )
        registry_map: Dict[str, tuple] = {row[0]: row for row in registry_rows}

        datasets: List[DatasetSlotStatus] = []
        total_records = 0
        for contract in SYNTHETIC_DATASET_CONTRACTS:
            row = registry_map.get(contract.dataset_name)
            row_count = int(row[2]) if row else 0
            total_records += row_count
            datasets.append(
                DatasetSlotStatus(
                    dataset_name=contract.dataset_name,
                    expected_filename=contract.filename,
                    row_count=row_count,
                    last_ingested_at=row[3] if row else None,
                    status=str(row[4]) if row else "awaiting_ingestion",
                    required_columns=list(contract.required_columns),
                    description=contract.description,
                )
            )

        run_rows = self._db_manager.fetch_all(
            """
            SELECT run_id, source_label, status, started_at, completed_at,
                   total_rows_read, total_rows_accepted, total_rows_rejected
            FROM ingestion_runs
            ORDER BY started_at DESC
            LIMIT 10
            """
        )
        recent_runs = [
            IngestionRunSummary(
                run_id=str(row[0]),
                source_label=str(row[1]),
                status=str(row[2]),
                started_at=row[3],
                completed_at=row[4],
                total_rows_read=int(row[5]),
                total_rows_accepted=int(row[6]),
                total_rows_rejected=int(row[7]),
            )
            for row in run_rows
        ]

        latest_run_id = recent_runs[0].run_id if recent_runs else None
        if latest_run_id:
            rejected_sum_row = self._db_manager.fetch_one(
                "SELECT COALESCE(SUM(rejected_count), 0) FROM rejection_audit WHERE run_id = ?",
                [latest_run_id],
            )
            total_rejected = int(rejected_sum_row[0]) if rejected_sum_row else 0
        else:
            total_rejected = 0

        storage_mode = "in_memory" if self._settings.duckdb_path == ":memory:" else "file_backed"

        return SystemOverviewResponse(
            has_ingested_data=total_records > 0,
            total_standardized_records=total_records,
            total_rejected_records=total_rejected,
            privacy_min_cell_size=self._settings.privacy_min_cell_size,
            duckdb_storage_mode=storage_mode,
            datasets=datasets,
            recent_runs=recent_runs,
        )
