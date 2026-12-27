"""DuckDB analytical engine connection, metadata schema, and standardized clinical tables."""

from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional, Tuple

import duckdb


SCHEMA_DDL = """
CREATE TABLE IF NOT EXISTS ingestion_runs (
    run_id VARCHAR PRIMARY KEY,
    source_label VARCHAR NOT NULL,
    status VARCHAR NOT NULL,
    started_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    total_rows_read BIGINT NOT NULL DEFAULT 0,
    total_rows_accepted BIGINT NOT NULL DEFAULT 0,
    total_rows_rejected BIGINT NOT NULL DEFAULT 0,
    missing_value_count BIGINT NOT NULL DEFAULT 0,
    duplicate_count BIGINT NOT NULL DEFAULT 0,
    invalid_date_count BIGINT NOT NULL DEFAULT 0,
    unknown_patient_count BIGINT NOT NULL DEFAULT 0,
    unsupported_unit_count BIGINT NOT NULL DEFAULT 0,
    normalized_meds_count BIGINT NOT NULL DEFAULT 0,
    normalized_hba1c_count BIGINT NOT NULL DEFAULT 0,
    duration_seconds DOUBLE NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS dataset_registry (
    dataset_name VARCHAR PRIMARY KEY,
    expected_filename VARCHAR NOT NULL,
    row_count BIGINT NOT NULL DEFAULT 0,
    last_ingested_at TIMESTAMP,
    status VARCHAR NOT NULL DEFAULT 'awaiting_ingestion'
);

CREATE TABLE IF NOT EXISTS dataset_file_metrics (
    metric_id VARCHAR PRIMARY KEY,
    run_id VARCHAR NOT NULL,
    dataset_name VARCHAR NOT NULL,
    source_file VARCHAR NOT NULL,
    rows_loaded BIGINT NOT NULL DEFAULT 0,
    rows_accepted BIGINT NOT NULL DEFAULT 0,
    rows_rejected BIGINT NOT NULL DEFAULT 0,
    missing_values BIGINT NOT NULL DEFAULT 0,
    duplicate_rows BIGINT NOT NULL DEFAULT 0,
    unknown_patient_refs BIGINT NOT NULL DEFAULT 0,
    invalid_dates BIGINT NOT NULL DEFAULT 0,
    unsupported_units BIGINT NOT NULL DEFAULT 0,
    normalized_records BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS rejection_audit (
    rejection_id VARCHAR PRIMARY KEY,
    run_id VARCHAR NOT NULL,
    source_file VARCHAR NOT NULL,
    processing_stage VARCHAR NOT NULL DEFAULT 'validation',
    reason_code VARCHAR NOT NULL,
    rejected_count BIGINT NOT NULL DEFAULT 0,
    recorded_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS restricted_audit_quarantine (
    quarantine_id VARCHAR PRIMARY KEY,
    run_id VARCHAR NOT NULL,
    source_file VARCHAR NOT NULL,
    processing_stage VARCHAR NOT NULL,
    reason_code VARCHAR NOT NULL,
    original_value VARCHAR,
    original_unit VARCHAR,
    recorded_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS patients_standardized (
    patient_pseudonym VARCHAR NOT NULL,
    birth_date DATE NOT NULL,
    death_date DATE,
    gender VARCHAR,
    race VARCHAR,
    ethnicity VARCHAR,
    state VARCHAR,
    run_id VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS conditions_standardized (
    condition_pk VARCHAR NOT NULL,
    patient_pseudonym VARCHAR NOT NULL,
    start_date DATE NOT NULL,
    stop_date DATE,
    snomed_code VARCHAR NOT NULL,
    description VARCHAR NOT NULL,
    run_id VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS medications_standardized (
    medication_pk VARCHAR NOT NULL,
    patient_pseudonym VARCHAR NOT NULL,
    start_date DATE NOT NULL,
    stop_date DATE,
    rxnorm_code VARCHAR,
    original_description VARCHAR NOT NULL,
    generic_name VARCHAR NOT NULL,
    normalization_status VARCHAR NOT NULL,
    run_id VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS observations_standardized (
    observation_pk VARCHAR NOT NULL,
    patient_pseudonym VARCHAR NOT NULL,
    observation_date DATE NOT NULL,
    loinc_code VARCHAR NOT NULL,
    description VARCHAR,
    numeric_value DOUBLE,
    text_value VARCHAR,
    unit VARCHAR,
    is_hba1c BOOLEAN NOT NULL DEFAULT FALSE,
    hba1c_pct DOUBLE,
    normalization_status VARCHAR NOT NULL,
    run_id VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS research_sessions (
    session_id VARCHAR PRIMARY KEY,
    parent_session_id VARCHAR,
    title VARCHAR NOT NULL,
    saved BOOLEAN NOT NULL DEFAULT FALSE,
    question_text VARCHAR NOT NULL,
    status VARCHAR NOT NULL,
    dataset_fingerprint VARCHAR,
    plan_json VARCHAR NOT NULL,
    result_json VARCHAR,
    created_at TIMESTAMP NOT NULL
);
"""

EXPECTED_DATASETS: Tuple[Tuple[str, str], ...] = (
    ("patients", "patients.csv"),
    ("conditions", "conditions.csv"),
    ("medications", "medications.csv"),
    ("observations", "observations.csv"),
)


class DuckDBManager:
    """Thread-safe lifecycle and query wrapper for DuckDB."""

    def __init__(self, db_path: str = ":memory:") -> None:
        self._db_path = db_path
        self._lock = Lock()
        self._conn: Optional[duckdb.DuckDBPyConnection] = None

    @property
    def db_path(self) -> str:
        """Return configured DuckDB path."""
        return self._db_path

    def connect(self) -> duckdb.DuckDBPyConnection:
        """Open connection if needed and ensure system metadata schema exists."""
        with self._lock:
            if self._conn is None:
                self._open_unlocked()
            return self._conn  # type: ignore[return-value]

    def _initialize_schema_locked(self, conn: duckdb.DuckDBPyConnection) -> None:
        """Create baseline metadata and standardized tables without fabricating data."""
        for statement in SCHEMA_DDL.strip().split(";"):
            sql = statement.strip()
            if sql:
                conn.execute(sql)

        # Safe forward-compatible column migrations for existing Phase 1 DB files
        migration_statements = (
            "ALTER TABLE ingestion_runs ADD COLUMN IF NOT EXISTS missing_value_count BIGINT DEFAULT 0",
            "ALTER TABLE ingestion_runs ADD COLUMN IF NOT EXISTS duplicate_count BIGINT DEFAULT 0",
            "ALTER TABLE ingestion_runs ADD COLUMN IF NOT EXISTS invalid_date_count BIGINT DEFAULT 0",
            "ALTER TABLE ingestion_runs ADD COLUMN IF NOT EXISTS unknown_patient_count BIGINT DEFAULT 0",
            "ALTER TABLE ingestion_runs ADD COLUMN IF NOT EXISTS unsupported_unit_count BIGINT DEFAULT 0",
            "ALTER TABLE ingestion_runs ADD COLUMN IF NOT EXISTS normalized_meds_count BIGINT DEFAULT 0",
            "ALTER TABLE ingestion_runs ADD COLUMN IF NOT EXISTS normalized_hba1c_count BIGINT DEFAULT 0",
            "ALTER TABLE ingestion_runs ADD COLUMN IF NOT EXISTS duration_seconds DOUBLE DEFAULT 0.0",
            "ALTER TABLE rejection_audit ADD COLUMN IF NOT EXISTS processing_stage VARCHAR DEFAULT 'validation'",
            "ALTER TABLE research_sessions ADD COLUMN IF NOT EXISTS dataset_fingerprint VARCHAR",
        )
        for stmt in migration_statements:
            conn.execute(stmt)

        for dataset_name, filename in EXPECTED_DATASETS:
            conn.execute(
                """
                INSERT INTO dataset_registry (dataset_name, expected_filename, row_count, status)
                VALUES (?, ?, 0, 'awaiting_ingestion')
                ON CONFLICT (dataset_name) DO NOTHING
                """,
                [dataset_name, filename],
            )

    def _open_unlocked(self) -> duckdb.DuckDBPyConnection:
        if self._db_path != ":memory:":
            Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = duckdb.connect(database=self._db_path)
        self._initialize_schema_locked(self._conn)
        return self._conn

    def check_health(self) -> Dict[str, Any]:
        """Run a lightweight SQL probe against DuckDB and return engine diagnostics."""
        with self._lock:
            conn = self._conn or self._open_unlocked()
            probe_result = conn.execute("SELECT 1, version()").fetchone()
            return {
                "connected": bool(probe_result and probe_result[0] == 1),
                "engine_version": str(probe_result[1]) if probe_result else "unknown",
                "storage_mode": "in_memory" if self._db_path == ":memory:" else "file_backed",
            }

    def execute(self, query: str, params: Optional[List[Any]] = None) -> None:
        """Execute a write/DDL statement safely under lock."""
        with self._lock:
            conn = self._conn or self._open_unlocked()
            conn.execute(query, params or [])

    def execute_in_transaction(self, callback: Any) -> Any:
        """Run a multi-statement callable atomically under lock."""
        with self._lock:
            conn = self._conn or self._open_unlocked()
            return callback(conn)

    def fetch_all(self, query: str, params: Optional[List[Any]] = None) -> List[Tuple[Any, ...]]:
        """Execute a read query safely under lock and return all rows."""
        with self._lock:
            conn = self._conn or self._open_unlocked()
            return conn.execute(query, params or []).fetchall()

    def fetch_one(self, query: str, params: Optional[List[Any]] = None) -> Optional[Tuple[Any, ...]]:
        """Execute a read query safely under lock and return a single row."""
        with self._lock:
            conn = self._conn or self._open_unlocked()
            return conn.execute(query, params or []).fetchone()

    def close(self) -> None:
        """Close the underlying DuckDB connection cleanly."""
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None
