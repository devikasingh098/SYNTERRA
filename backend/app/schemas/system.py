"""System overview and empty-state workspace schemas."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class DatasetSlotStatus(BaseModel):
    """Metadata status for one expected clinical CSV dataset."""

    dataset_name: str
    expected_filename: str
    row_count: int = Field(ge=0)
    last_ingested_at: Optional[datetime] = None
    status: str
    required_columns: List[str]
    description: str


class IngestionRunSummary(BaseModel):
    """Summary of a recorded ingestion run from DuckDB."""

    run_id: str
    source_label: str
    status: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    total_rows_read: int = Field(ge=0)
    total_rows_accepted: int = Field(ge=0)
    total_rows_rejected: int = Field(ge=0)


class SystemOverviewResponse(BaseModel):
    """Real-time workspace state queried directly from DuckDB metadata tables."""

    phase: str = "Phase 1 — Foundation"
    has_ingested_data: bool
    total_standardized_records: int = Field(ge=0)
    total_rejected_records: int = Field(ge=0)
    privacy_min_cell_size: int = Field(ge=10)
    duckdb_storage_mode: Literal["in_memory", "file_backed"]
    datasets: List[DatasetSlotStatus]
    recent_runs: List[IngestionRunSummary]


class ErrorResponse(BaseModel):
    """Standardized error envelope without sensitive internals."""

    error: str
    detail: str
    request_id: Optional[str] = None
