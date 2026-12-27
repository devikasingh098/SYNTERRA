"""Streaming DuckDB clinical data ingestion, validation, normalization, and pseudonymization engine."""

import csv
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
import hashlib
import logging
from pathlib import Path
import time
from typing import Dict, List, Optional, Sequence, Tuple
import uuid

import duckdb

from app.config import Settings
from app.database import DuckDBManager
from app.pipeline.contracts import validate_input_directory
from app.pipeline.normalizers import (
    HBA1C_LOINC_CODE,
    normalize_clinical_date,
    normalize_medication_name,
)
from app.security.pseudonymizer import pseudonymize_identifier

logger = logging.getLogger("synterra.pipeline")


@dataclass
class FileIngestionMetrics:
    """Accounting metrics for a single ingested CSV file."""

    dataset_name: str
    source_file: str
    rows_loaded: int = 0
    rows_accepted: int = 0
    rows_rejected: int = 0
    missing_values: int = 0
    duplicate_rows: int = 0
    unknown_patient_refs: int = 0
    invalid_dates: int = 0
    unsupported_units: int = 0
    normalized_records: int = 0


@dataclass
class PipelineRunResult:
    """Summary of an end-to-end clinical ingestion pipeline execution."""

    run_id: str
    source_label: str
    status: str
    duration_seconds: float
    total_rows_read: int
    total_rows_accepted: int
    total_rows_rejected: int
    normalized_meds_count: int
    normalized_hba1c_count: int
    file_metrics: List[FileIngestionMetrics] = field(default_factory=list)


def _read_csv_header_map(csv_path: Path) -> Dict[str, str]:
    """Read only the header row of a CSV file and map lowercase names to actual headers."""
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
    if not header:
        raise ValueError(f"CSV file is empty or missing header row: {csv_path.name}")
    return {col.strip().lower(): col.strip() for col in header if col and col.strip()}


def _resolve_column(
    header_map: Dict[str, str],
    candidates: Sequence[str],
    *,
    required: bool,
    filename: str,
) -> Optional[str]:
    """Resolve the first matching column name from candidate aliases."""
    for candidate in candidates:
        matched = header_map.get(candidate.lower())
        if matched:
            return matched
    if required:
        raise ValueError(
            f"Missing required column in {filename}. Expected one of: {', '.join(candidates)}"
        )
    return None


def _sql_ident(name: str) -> str:
    """Quote a SQL identifier safely."""
    escaped = name.replace('"', '""')
    return f'"{escaped}"'


def _date_parse_sql(col_expr: str) -> str:
    """DuckDB SQL expression converting ISO date/timestamp or slash formats to DATE."""
    trimmed = f"NULLIF(TRIM({col_expr}), '')"
    return f"""
    CASE
        WHEN {trimmed} IS NULL THEN NULL
        WHEN regexp_matches({trimmed}, '^\\d{{4}}-\\d{{2}}-\\d{{2}}([T\\s].*)?$')
            THEN TRY_CAST(substr({trimmed}, 1, 10) AS DATE)
        WHEN regexp_matches({trimmed}, '^\\d{{4}}/\\d{{2}}/\\d{{2}}$')
            THEN TRY_CAST(STRPTIME({trimmed}, '%Y/%m/%d') AS DATE)
        WHEN regexp_matches({trimmed}, '^\\d{{2}}/\\d{{2}}/\\d{{4}}$')
            THEN TRY_CAST(STRPTIME({trimmed}, '%m/%d/%Y') AS DATE)
        WHEN regexp_matches({trimmed}, '^\\d{{2}}-\\d{{2}}-\\d{{4}}$')
            THEN TRY_CAST(STRPTIME({trimmed}, '%d-%m-%Y') AS DATE)
        ELSE NULL
    END
    """


class ClinicalPipelineEngine:
    """Executes streaming DuckDB ingestion, normalization, and pseudonymization."""

    def __init__(self, settings: Settings, db_manager: DuckDBManager) -> None:
        self._settings = settings
        self._db_manager = db_manager

    def run(self, input_dir: str, reference_today: Optional[date] = None) -> PipelineRunResult:
        """Validate and process all four synthetic CSV files from input_dir."""
        started_monotonic = time.monotonic()
        started_ts = datetime.now(timezone.utc)
        resolved_files = validate_input_directory(input_dir)
        input_path = Path(input_dir).expanduser().resolve()
        source_label = input_path.name or str(input_path)
        run_id = f"RUN-{started_ts.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
        today = reference_today or date.today()

        logger.info(
            "Starting clinical pipeline execution",
            extra={"extra_fields": {"run_id": run_id, "source_label": source_label}},
        )

        def _execute_transaction(conn: duckdb.DuckDBPyConnection) -> PipelineRunResult:
            conn.execute("BEGIN TRANSACTION")
            try:
                # Clear prior standardized snapshot for deterministic repeatable execution
                conn.execute("DELETE FROM patients_standardized")
                conn.execute("DELETE FROM conditions_standardized")
                conn.execute("DELETE FROM medications_standardized")
                conn.execute("DELETE FROM observations_standardized")

                metrics_list: List[FileIngestionMetrics] = []
                rejection_events: List[Tuple[str, str, str, int]] = []

                patients_m, pat_rej = self._ingest_patients(
                    conn, resolved_files["patients"], run_id, today
                )
                metrics_list.append(patients_m)
                rejection_events.extend(pat_rej)

                cond_m, cond_rej = self._ingest_conditions(
                    conn, resolved_files["conditions"], run_id, today
                )
                metrics_list.append(cond_m)
                rejection_events.extend(cond_rej)

                med_m, med_rej = self._ingest_medications(
                    conn, resolved_files["medications"], run_id, today
                )
                metrics_list.append(med_m)
                rejection_events.extend(med_rej)

                obs_m, obs_rej = self._ingest_observations(
                    conn, resolved_files["observations"], run_id, today
                )
                metrics_list.append(obs_m)
                rejection_events.extend(obs_rej)

                # Drop transient raw-to-pseudonym mapping before committing
                conn.execute("DROP TABLE IF EXISTS _session_patient_id_map")

                completed_ts = datetime.now(timezone.utc)
                duration = round(max(0.001, time.monotonic() - started_monotonic), 3)

                total_read = sum(m.rows_loaded for m in metrics_list)
                total_accepted = sum(m.rows_accepted for m in metrics_list)
                total_rejected = sum(m.rows_rejected for m in metrics_list)

                conn.execute(
                    """
                    INSERT INTO ingestion_runs (
                        run_id, source_label, status, started_at, completed_at,
                        total_rows_read, total_rows_accepted, total_rows_rejected,
                        missing_value_count, duplicate_count, invalid_date_count,
                        unknown_patient_count, unsupported_unit_count,
                        normalized_meds_count, normalized_hba1c_count, duration_seconds
                    ) VALUES (?, ?, 'completed', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        run_id,
                        source_label,
                        started_ts,
                        completed_ts,
                        total_read,
                        total_accepted,
                        total_rejected,
                        sum(m.missing_values for m in metrics_list),
                        sum(m.duplicate_rows for m in metrics_list),
                        sum(m.invalid_dates for m in metrics_list),
                        sum(m.unknown_patient_refs for m in metrics_list),
                        sum(m.unsupported_units for m in metrics_list),
                        med_m.normalized_records,
                        obs_m.normalized_records,
                        duration,
                    ],
                )

                for m in metrics_list:
                    conn.execute(
                        """
                        INSERT INTO dataset_file_metrics (
                            metric_id, run_id, dataset_name, source_file,
                            rows_loaded, rows_accepted, rows_rejected,
                            missing_values, duplicate_rows, unknown_patient_refs,
                            invalid_dates, unsupported_units, normalized_records
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        [
                            f"{run_id}-{m.dataset_name}",
                            run_id,
                            m.dataset_name,
                            m.source_file,
                            m.rows_loaded,
                            m.rows_accepted,
                            m.rows_rejected,
                            m.missing_values,
                            m.duplicate_rows,
                            m.unknown_patient_refs,
                            m.invalid_dates,
                            m.unsupported_units,
                            m.normalized_records,
                        ],
                    )
                    conn.execute(
                        """
                        UPDATE dataset_registry
                        SET row_count = ?, last_ingested_at = ?, status = 'standardized'
                        WHERE dataset_name = ?
                        """,
                        [m.rows_accepted, completed_ts, m.dataset_name],
                    )

                for idx, (src_file, stage, reason_code, count) in enumerate(rejection_events):
                    if count > 0:
                        conn.execute(
                            """
                            INSERT INTO rejection_audit (
                                rejection_id, run_id, source_file, processing_stage,
                                reason_code, rejected_count, recorded_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?)
                            """,
                            [
                                f"{run_id}-REJ-{idx:03d}",
                                run_id,
                                src_file,
                                stage,
                                reason_code,
                                count,
                                completed_ts,
                            ],
                        )

                conn.execute("COMMIT")

                logger.info(
                    "Clinical pipeline completed",
                    extra={
                        "extra_fields": {
                            "run_id": run_id,
                            "total_rows_read": total_read,
                            "total_rows_accepted": total_accepted,
                            "total_rows_rejected": total_rejected,
                            "duration_seconds": duration,
                        }
                    },
                )

                return PipelineRunResult(
                    run_id=run_id,
                    source_label=source_label,
                    status="completed",
                    duration_seconds=duration,
                    total_rows_read=total_read,
                    total_rows_accepted=total_accepted,
                    total_rows_rejected=total_rejected,
                    normalized_meds_count=med_m.normalized_records,
                    normalized_hba1c_count=obs_m.normalized_records,
                    file_metrics=metrics_list,
                )
            except Exception:
                conn.execute("ROLLBACK")
                conn.execute("DROP TABLE IF EXISTS _session_patient_id_map")
                raise

        return self._db_manager.execute_in_transaction(_execute_transaction)

    def _ingest_patients(
        self,
        conn: duckdb.DuckDBPyConnection,
        csv_path: Path,
        run_id: str,
        today: date,
    ) -> Tuple[FileIngestionMetrics, List[Tuple[str, str, str, int]]]:
        header_map = _read_csv_header_map(csv_path)
        id_col = _resolve_column(header_map, ("Id", "patient_id", "id"), required=True, filename=csv_path.name)
        birth_col = _resolve_column(header_map, ("BIRTHDATE", "birth_date", "dob"), required=True, filename=csv_path.name)
        death_col = _resolve_column(header_map, ("DEATHDATE", "death_date"), required=False, filename=csv_path.name)
        gender_col = _resolve_column(header_map, ("GENDER", "gender", "sex"), required=False, filename=csv_path.name)
        race_col = _resolve_column(header_map, ("RACE", "race"), required=False, filename=csv_path.name)
        ethnicity_col = _resolve_column(header_map, ("ETHNICITY", "ethnicity"), required=False, filename=csv_path.name)
        state_col = _resolve_column(header_map, ("STATE", "state"), required=False, filename=csv_path.name)

        metrics = FileIngestionMetrics(dataset_name="patients", source_file=csv_path.name)

        conn.execute("DROP TABLE IF EXISTS temp._stg_patients")
        conn.execute(
            """
            CREATE TEMP TABLE _stg_patients AS
            SELECT * FROM read_csv(?, all_varchar=true, header=true, ignore_errors=false)
            """,
            [str(csv_path)],
        )

        metrics.rows_loaded = int(conn.execute("SELECT COUNT(*) FROM temp._stg_patients").fetchone()[0])

        death_expr = _sql_ident(death_col) if death_col else "NULL::VARCHAR"
        gender_expr = f"NULLIF(TRIM({_sql_ident(gender_col)}), '')" if gender_col else "NULL::VARCHAR"
        race_expr = f"NULLIF(TRIM({_sql_ident(race_col)}), '')" if race_col else "NULL::VARCHAR"
        ethnicity_expr = f"NULLIF(TRIM({_sql_ident(ethnicity_col)}), '')" if ethnicity_col else "NULL::VARCHAR"
        state_expr = f"NULLIF(TRIM({_sql_ident(state_col)}), '')" if state_col else "NULL::VARCHAR"

        conn.execute("DROP TABLE IF EXISTS temp._val_patients")
        conn.execute(
            f"""
            CREATE TEMP TABLE _val_patients AS
            SELECT
                ROW_NUMBER() OVER () AS row_num,
                NULLIF(TRIM({_sql_ident(id_col)}), '') AS raw_id,
                NULLIF(TRIM({_sql_ident(birth_col)}), '') AS raw_birth,
                NULLIF(TRIM({death_expr}), '') AS raw_death,
                ({_date_parse_sql(_sql_ident(birth_col))}) AS parsed_birth,
                ({_date_parse_sql(death_expr)}) AS parsed_death,
                {gender_expr} AS gender,
                {race_expr} AS race,
                {ethnicity_expr} AS ethnicity,
                {state_expr} AS state
            FROM temp._stg_patients
            """
        )

        # Evaluate rejection reasons deterministically per row
        conn.execute("DROP TABLE IF EXISTS temp._classified_patients")
        conn.execute(
            f"""
            CREATE TEMP TABLE _classified_patients AS
            SELECT
                *,
                CASE
                    WHEN raw_id IS NULL OR raw_birth IS NULL THEN 'MISSING_MANDATORY_FIELD'
                    WHEN parsed_birth IS NULL
                         OR parsed_birth < DATE '1900-01-01'
                         OR parsed_birth > DATE '{today.isoformat()}' THEN 'INVALID_BIRTHDATE'
                    WHEN raw_death IS NOT NULL AND (
                        parsed_death IS NULL
                        OR parsed_death < DATE '1900-01-01'
                        OR parsed_death > DATE '{today.isoformat()}'
                        OR parsed_death < parsed_birth
                    ) THEN 'INVALID_DEATHDATE'
                    ELSE NULL
                END AS reject_reason
            FROM temp._val_patients
            """
        )

        # Deduplicate valid raw_ids
        conn.execute("DROP TABLE IF EXISTS temp._dedup_patients")
        conn.execute(
            """
            CREATE TEMP TABLE _dedup_patients AS
            SELECT
                *,
                CASE
                    WHEN reject_reason IS NOT NULL THEN reject_reason
                    WHEN ROW_NUMBER() OVER (
                        PARTITION BY raw_id
                        ORDER BY row_num
                    ) > 1 THEN 'DUPLICATE_PATIENT_RECORD'
                    ELSE NULL
                END AS final_reason
            FROM temp._classified_patients
            """
        )

        reason_counts = conn.execute(
            """
            SELECT final_reason, COUNT(*)
            FROM temp._dedup_patients
            WHERE final_reason IS NOT NULL
            GROUP BY final_reason
            """
        ).fetchall()

        rejection_events: List[Tuple[str, str, str, int]] = []
        for reason, cnt in reason_counts:
            c = int(cnt)
            metrics.rows_rejected += c
            if reason == "MISSING_MANDATORY_FIELD":
                metrics.missing_values += c
                rejection_events.append((csv_path.name, "validation", reason, c))
            elif reason in ("INVALID_BIRTHDATE", "INVALID_DEATHDATE"):
                metrics.invalid_dates += c
                rejection_events.append((csv_path.name, "normalization", reason, c))
            elif reason == "DUPLICATE_PATIENT_RECORD":
                metrics.duplicate_rows += c
                rejection_events.append((csv_path.name, "deduplication", reason, c))

        valid_rows = conn.execute(
            """
            SELECT raw_id, parsed_birth, parsed_death, gender, race, ethnicity, state
            FROM temp._dedup_patients
            WHERE final_reason IS NULL
            """
        ).fetchall()

        conn.execute("DROP TABLE IF EXISTS _session_patient_id_map")
        conn.execute(
            """
            CREATE TEMP TABLE _session_patient_id_map (
                raw_id VARCHAR PRIMARY KEY,
                patient_pseudonym VARCHAR NOT NULL
            )
            """
        )

        map_rows: List[Tuple[str, str]] = []
        standardized_rows: List[Tuple[object, ...]] = []
        seen_pseudonyms = set()

        for raw_id, bdate, ddate, gender, race, ethnicity, state in valid_rows:
            pseudonym = pseudonymize_identifier(str(raw_id), self._settings.pseudonym_salt)
            if pseudonym in seen_pseudonyms:
                metrics.duplicate_rows += 1
                metrics.rows_rejected += 1
                continue
            seen_pseudonyms.add(pseudonym)
            map_rows.append((str(raw_id), pseudonym))
            standardized_rows.append(
                (pseudonym, bdate, ddate, gender, race, ethnicity, state, run_id)
            )

        if map_rows:
            conn.executemany(
                "INSERT INTO _session_patient_id_map (raw_id, patient_pseudonym) VALUES (?, ?)",
                map_rows,
            )
            conn.executemany(
                """
                INSERT INTO patients_standardized (
                    patient_pseudonym, birth_date, death_date, gender,
                    race, ethnicity, state, run_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                standardized_rows,
            )

        metrics.rows_accepted = len(standardized_rows)
        conn.execute("DROP TABLE IF EXISTS temp._stg_patients")
        conn.execute("DROP TABLE IF EXISTS temp._val_patients")
        conn.execute("DROP TABLE IF EXISTS temp._classified_patients")
        conn.execute("DROP TABLE IF EXISTS temp._dedup_patients")
        return metrics, rejection_events

    def _ingest_conditions(
        self,
        conn: duckdb.DuckDBPyConnection,
        csv_path: Path,
        run_id: str,
        today: date,
    ) -> Tuple[FileIngestionMetrics, List[Tuple[str, str, str, int]]]:
        header_map = _read_csv_header_map(csv_path)
        start_col = _resolve_column(header_map, ("START", "start_date"), required=True, filename=csv_path.name)
        stop_col = _resolve_column(header_map, ("STOP", "stop_date"), required=False, filename=csv_path.name)
        pat_col = _resolve_column(header_map, ("PATIENT", "patient_id"), required=True, filename=csv_path.name)
        code_col = _resolve_column(header_map, ("CODE", "snomed_code"), required=True, filename=csv_path.name)
        desc_col = _resolve_column(header_map, ("DESCRIPTION", "description"), required=True, filename=csv_path.name)

        metrics = FileIngestionMetrics(dataset_name="conditions", source_file=csv_path.name)

        conn.execute("DROP TABLE IF EXISTS temp._stg_conditions")
        conn.execute(
            "CREATE TEMP TABLE _stg_conditions AS SELECT * FROM read_csv(?, all_varchar=true, header=true, ignore_errors=false)",
            [str(csv_path)],
        )
        metrics.rows_loaded = int(conn.execute("SELECT COUNT(*) FROM temp._stg_conditions").fetchone()[0])

        stop_expr = _sql_ident(stop_col) if stop_col else "NULL::VARCHAR"

        conn.execute("DROP TABLE IF EXISTS temp._eval_conditions")
        conn.execute(
            f"""
            CREATE TEMP TABLE _eval_conditions AS
            SELECT
                ROW_NUMBER() OVER () AS row_num,
                NULLIF(TRIM(s.{_sql_ident(pat_col)}), '') AS raw_patient,
                m.patient_pseudonym,
                NULLIF(TRIM(s.{_sql_ident(start_col)}), '') AS raw_start,
                NULLIF(TRIM({stop_expr}), '') AS raw_stop,
                ({_date_parse_sql(f's.{_sql_ident(start_col)}')}) AS start_date,
                ({_date_parse_sql(stop_expr)}) AS stop_date,
                NULLIF(TRIM(s.{_sql_ident(code_col)}), '') AS snomed_code,
                NULLIF(TRIM(s.{_sql_ident(desc_col)}), '') AS description
            FROM temp._stg_conditions s
            LEFT JOIN _session_patient_id_map m
                ON NULLIF(TRIM(s.{_sql_ident(pat_col)}), '') = m.raw_id
            """
        )

        conn.execute("DROP TABLE IF EXISTS temp._final_conditions")
        conn.execute(
            f"""
            CREATE TEMP TABLE _final_conditions AS
            SELECT
                *,
                CASE
                    WHEN raw_patient IS NULL OR raw_start IS NULL OR snomed_code IS NULL OR description IS NULL
                        THEN 'MISSING_MANDATORY_FIELD'
                    WHEN start_date IS NULL
                         OR start_date < DATE '1900-01-01'
                         OR start_date > DATE '{today.isoformat()}'
                        THEN 'INVALID_START_DATE'
                    WHEN raw_stop IS NOT NULL AND (
                        stop_date IS NULL
                        OR stop_date < DATE '1900-01-01'
                        OR stop_date > DATE '{today.isoformat()}'
                        OR stop_date < start_date
                    ) THEN 'INVALID_STOP_DATE'
                    WHEN patient_pseudonym IS NULL
                        THEN 'UNKNOWN_PATIENT_REFERENCE'
                    ELSE NULL
                END AS base_reason
            FROM temp._eval_conditions
            """
        )

        conn.execute("DROP TABLE IF EXISTS temp._dedup_conditions")
        conn.execute(
            """
            CREATE TEMP TABLE _dedup_conditions AS
            SELECT
                *,
                CASE
                    WHEN base_reason IS NOT NULL THEN base_reason
                    WHEN ROW_NUMBER() OVER (
                        PARTITION BY patient_pseudonym, start_date, COALESCE(stop_date, DATE '9999-12-31'), snomed_code
                        ORDER BY row_num
                    ) > 1 THEN 'DUPLICATE_CONDITION_RECORD'
                    ELSE NULL
                END AS final_reason
            FROM temp._final_conditions
            """
        )

        rejection_events: List[Tuple[str, str, str, int]] = []
        for reason, cnt in conn.execute(
            "SELECT final_reason, COUNT(*) FROM temp._dedup_conditions WHERE final_reason IS NOT NULL GROUP BY final_reason"
        ).fetchall():
            c = int(cnt)
            metrics.rows_rejected += c
            if reason == "MISSING_MANDATORY_FIELD":
                metrics.missing_values += c
                rejection_events.append((csv_path.name, "validation", reason, c))
            elif reason in ("INVALID_START_DATE", "INVALID_STOP_DATE"):
                metrics.invalid_dates += c
                rejection_events.append((csv_path.name, "normalization", reason, c))
            elif reason == "UNKNOWN_PATIENT_REFERENCE":
                metrics.unknown_patient_refs += c
                rejection_events.append((csv_path.name, "referential_integrity", reason, c))
            elif reason == "DUPLICATE_CONDITION_RECORD":
                metrics.duplicate_rows += c
                rejection_events.append((csv_path.name, "deduplication", reason, c))

        conn.execute(
            """
            INSERT INTO conditions_standardized (
                condition_pk, patient_pseudonym, start_date, stop_date,
                snomed_code, description, run_id
            )
            SELECT
                md5(patient_pseudonym || '|' || CAST(start_date AS VARCHAR) || '|' || COALESCE(CAST(stop_date AS VARCHAR), '') || '|' || snomed_code),
                patient_pseudonym,
                start_date,
                stop_date,
                snomed_code,
                description,
                ?
            FROM temp._dedup_conditions
            WHERE final_reason IS NULL
            """,
            [run_id],
        )

        metrics.rows_accepted = int(
            conn.execute("SELECT COUNT(*) FROM temp._dedup_conditions WHERE final_reason IS NULL").fetchone()[0]
        )
        conn.execute("DROP TABLE IF EXISTS temp._stg_conditions")
        conn.execute("DROP TABLE IF EXISTS temp._eval_conditions")
        conn.execute("DROP TABLE IF EXISTS temp._final_conditions")
        conn.execute("DROP TABLE IF EXISTS temp._dedup_conditions")
        return metrics, rejection_events

    def _ingest_medications(
        self,
        conn: duckdb.DuckDBPyConnection,
        csv_path: Path,
        run_id: str,
        today: date,
    ) -> Tuple[FileIngestionMetrics, List[Tuple[str, str, str, int]]]:
        header_map = _read_csv_header_map(csv_path)
        start_col = _resolve_column(header_map, ("START", "start_date"), required=True, filename=csv_path.name)
        stop_col = _resolve_column(header_map, ("STOP", "stop_date"), required=False, filename=csv_path.name)
        pat_col = _resolve_column(header_map, ("PATIENT", "patient_id"), required=True, filename=csv_path.name)
        code_col = _resolve_column(header_map, ("CODE", "rxnorm_code"), required=True, filename=csv_path.name)
        desc_col = _resolve_column(header_map, ("DESCRIPTION", "description"), required=True, filename=csv_path.name)

        metrics = FileIngestionMetrics(dataset_name="medications", source_file=csv_path.name)

        conn.execute("DROP TABLE IF EXISTS temp._stg_medications")
        conn.execute(
            "CREATE TEMP TABLE _stg_medications AS SELECT * FROM read_csv(?, all_varchar=true, header=true, ignore_errors=false)",
            [str(csv_path)],
        )
        metrics.rows_loaded = int(conn.execute("SELECT COUNT(*) FROM temp._stg_medications").fetchone()[0])

        stop_expr = _sql_ident(stop_col) if stop_col else "NULL::VARCHAR"

        conn.execute("DROP TABLE IF EXISTS temp._eval_medications")
        conn.execute(
            f"""
            CREATE TEMP TABLE _eval_medications AS
            SELECT
                ROW_NUMBER() OVER () AS row_num,
                NULLIF(TRIM(s.{_sql_ident(pat_col)}), '') AS raw_patient,
                m.patient_pseudonym,
                NULLIF(TRIM(s.{_sql_ident(start_col)}), '') AS raw_start,
                NULLIF(TRIM({stop_expr}), '') AS raw_stop,
                ({_date_parse_sql(f's.{_sql_ident(start_col)}')}) AS start_date,
                ({_date_parse_sql(stop_expr)}) AS stop_date,
                NULLIF(TRIM(s.{_sql_ident(code_col)}), '') AS rxnorm_code,
                NULLIF(TRIM(s.{_sql_ident(desc_col)}), '') AS description
            FROM temp._stg_medications s
            LEFT JOIN _session_patient_id_map m
                ON NULLIF(TRIM(s.{_sql_ident(pat_col)}), '') = m.raw_id
            """
        )

        conn.execute("DROP TABLE IF EXISTS temp._final_medications")
        conn.execute(
            f"""
            CREATE TEMP TABLE _final_medications AS
            SELECT
                *,
                CASE
                    WHEN raw_patient IS NULL OR raw_start IS NULL OR description IS NULL
                        THEN 'MISSING_MANDATORY_FIELD'
                    WHEN start_date IS NULL
                         OR start_date < DATE '1900-01-01'
                         OR start_date > DATE '{today.isoformat()}'
                        THEN 'INVALID_START_DATE'
                    WHEN raw_stop IS NOT NULL AND (
                        stop_date IS NULL
                        OR stop_date < DATE '1900-01-01'
                        OR stop_date > DATE '{today.isoformat()}'
                        OR stop_date < start_date
                    ) THEN 'INVALID_STOP_DATE'
                    WHEN patient_pseudonym IS NULL
                        THEN 'UNKNOWN_PATIENT_REFERENCE'
                    ELSE NULL
                END AS base_reason
            FROM temp._eval_medications
            """
        )

        conn.execute("DROP TABLE IF EXISTS temp._dedup_medications")
        conn.execute(
            """
            CREATE TEMP TABLE _dedup_medications AS
            SELECT
                *,
                CASE
                    WHEN base_reason IS NOT NULL THEN base_reason
                    WHEN ROW_NUMBER() OVER (
                        PARTITION BY patient_pseudonym, start_date, COALESCE(stop_date, DATE '9999-12-31'), COALESCE(rxnorm_code, ''), description
                        ORDER BY row_num
                    ) > 1 THEN 'DUPLICATE_MEDICATION_RECORD'
                    ELSE NULL
                END AS final_reason
            FROM temp._final_medications
            """
        )

        rejection_events: List[Tuple[str, str, str, int]] = []
        for reason, cnt in conn.execute(
            "SELECT final_reason, COUNT(*) FROM temp._dedup_medications WHERE final_reason IS NOT NULL GROUP BY final_reason"
        ).fetchall():
            c = int(cnt)
            metrics.rows_rejected += c
            if reason == "MISSING_MANDATORY_FIELD":
                metrics.missing_values += c
                rejection_events.append((csv_path.name, "validation", reason, c))
            elif reason in ("INVALID_START_DATE", "INVALID_STOP_DATE"):
                metrics.invalid_dates += c
                rejection_events.append((csv_path.name, "normalization", reason, c))
            elif reason == "UNKNOWN_PATIENT_REFERENCE":
                metrics.unknown_patient_refs += c
                rejection_events.append((csv_path.name, "referential_integrity", reason, c))
            elif reason == "DUPLICATE_MEDICATION_RECORD":
                metrics.duplicate_rows += c
                rejection_events.append((csv_path.name, "deduplication", reason, c))

        # Normalize unique (rxnorm_code, description) combinations once in Python, then join in DuckDB
        unique_meds = conn.execute(
            """
            SELECT DISTINCT COALESCE(rxnorm_code, ''), description
            FROM temp._dedup_medications
            WHERE final_reason IS NULL
            """
        ).fetchall()

        conn.execute("DROP TABLE IF EXISTS temp._med_norm_lookup")
        conn.execute(
            """
            CREATE TEMP TABLE _med_norm_lookup (
                rxnorm_code VARCHAR,
                description VARCHAR,
                generic_name VARCHAR,
                normalization_status VARCHAR
            )
            """
        )

        norm_rows = []
        for code_val, desc_val in unique_meds:
            norm_res = normalize_medication_name(code_val, desc_val)
            norm_rows.append((code_val, desc_val, norm_res.generic_name, norm_res.status))

        if norm_rows:
            conn.executemany(
                "INSERT INTO temp._med_norm_lookup VALUES (?, ?, ?, ?)",
                norm_rows,
            )

        conn.execute(
            """
            INSERT INTO medications_standardized (
                medication_pk, patient_pseudonym, start_date, stop_date,
                rxnorm_code, original_description, generic_name,
                normalization_status, run_id
            )
            SELECT
                md5(d.patient_pseudonym || '|' || CAST(d.start_date AS VARCHAR) || '|' || COALESCE(CAST(d.stop_date AS VARCHAR), '') || '|' || COALESCE(d.rxnorm_code, '') || '|' || d.description),
                d.patient_pseudonym,
                d.start_date,
                d.stop_date,
                d.rxnorm_code,
                d.description,
                COALESCE(l.generic_name, LOWER(d.description)),
                COALESCE(l.normalization_status, 'unmapped_raw'),
                ?
            FROM temp._dedup_medications d
            LEFT JOIN temp._med_norm_lookup l
                ON COALESCE(d.rxnorm_code, '') = l.rxnorm_code AND d.description = l.description
            WHERE d.final_reason IS NULL
            """,
            [run_id],
        )

        metrics.rows_accepted = int(
            conn.execute("SELECT COUNT(*) FROM temp._dedup_medications WHERE final_reason IS NULL").fetchone()[0]
        )
        metrics.normalized_records = int(
            conn.execute(
                """
                SELECT COUNT(*) FROM medications_standardized
                WHERE run_id = ? AND normalization_status IN ('verified_rxnorm', 'description_normalized')
                """,
                [run_id],
            ).fetchone()[0]
        )

        conn.execute("DROP TABLE IF EXISTS temp._stg_medications")
        conn.execute("DROP TABLE IF EXISTS temp._eval_medications")
        conn.execute("DROP TABLE IF EXISTS temp._final_medications")
        conn.execute("DROP TABLE IF EXISTS temp._dedup_medications")
        conn.execute("DROP TABLE IF EXISTS temp._med_norm_lookup")
        return metrics, rejection_events

    def _ingest_observations(
        self,
        conn: duckdb.DuckDBPyConnection,
        csv_path: Path,
        run_id: str,
        today: date,
    ) -> Tuple[FileIngestionMetrics, List[Tuple[str, str, str, int]]]:
        header_map = _read_csv_header_map(csv_path)
        date_col = _resolve_column(header_map, ("DATE", "observation_date"), required=True, filename=csv_path.name)
        pat_col = _resolve_column(header_map, ("PATIENT", "patient_id"), required=True, filename=csv_path.name)
        enc_col = _resolve_column(header_map, ("ENCOUNTER", "encounter_id"), required=False, filename=csv_path.name)
        code_col = _resolve_column(header_map, ("CODE", "loinc_code"), required=True, filename=csv_path.name)
        desc_col = _resolve_column(header_map, ("DESCRIPTION", "description"), required=False, filename=csv_path.name)
        val_col = _resolve_column(header_map, ("VALUE", "value"), required=True, filename=csv_path.name)
        unit_col = _resolve_column(header_map, ("UNITS", "UNIT", "units", "unit"), required=False, filename=csv_path.name)

        metrics = FileIngestionMetrics(dataset_name="observations", source_file=csv_path.name)

        conn.execute("DROP TABLE IF EXISTS temp._stg_observations")
        conn.execute(
            "CREATE TEMP TABLE _stg_observations AS SELECT * FROM read_csv(?, all_varchar=true, header=true, ignore_errors=false)",
            [str(csv_path)],
        )
        metrics.rows_loaded = int(conn.execute("SELECT COUNT(*) FROM temp._stg_observations").fetchone()[0])

        enc_expr = f"NULLIF(TRIM(s.{_sql_ident(enc_col)}), '')" if enc_col else "NULL::VARCHAR"
        desc_expr = f"NULLIF(TRIM(s.{_sql_ident(desc_col)}), '')" if desc_col else "NULL::VARCHAR"
        unit_expr = f"NULLIF(TRIM(s.{_sql_ident(unit_col)}), '')" if unit_col else "NULL::VARCHAR"

        conn.execute("DROP TABLE IF EXISTS temp._eval_observations")
        conn.execute(
            f"""
            CREATE TEMP TABLE _eval_observations AS
            SELECT
                ROW_NUMBER() OVER () AS row_num,
                NULLIF(TRIM(s.{_sql_ident(pat_col)}), '') AS raw_patient,
                m.patient_pseudonym,
                {enc_expr} AS encounter_id,
                NULLIF(TRIM(s.{_sql_ident(date_col)}), '') AS raw_date,
                ({_date_parse_sql(f's.{_sql_ident(date_col)}')}) AS obs_date,
                NULLIF(TRIM(s.{_sql_ident(code_col)}), '') AS loinc_code,
                {desc_expr} AS description,
                NULLIF(TRIM(s.{_sql_ident(val_col)}), '') AS raw_value,
                TRY_CAST(NULLIF(TRIM(s.{_sql_ident(val_col)}), '') AS DOUBLE) AS numeric_value,
                {unit_expr} AS raw_unit
            FROM temp._stg_observations s
            LEFT JOIN _session_patient_id_map m
                ON NULLIF(TRIM(s.{_sql_ident(pat_col)}), '') = m.raw_id
            """
        )

        # HbA1c unit conversion and validation in DuckDB vectorized SQL (LOINC 4548-4)
        conn.execute("DROP TABLE IF EXISTS temp._norm_observations")
        conn.execute(
            f"""
            CREATE TEMP TABLE _norm_observations AS
            SELECT
                *,
                (loinc_code = '{HBA1C_LOINC_CODE}') AS is_hba1c,
                CASE
                    WHEN loinc_code <> '{HBA1C_LOINC_CODE}' THEN NULL::DOUBLE
                    WHEN numeric_value IS NULL THEN NULL::DOUBLE
                    WHEN LOWER(COALESCE(raw_unit, '')) IN ('%', 'percent', 'pct')
                        THEN ROUND(numeric_value, 2)
                    WHEN LOWER(COALESCE(raw_unit, '')) IN ('mmol/mol', 'mmol / mol')
                        THEN ROUND(0.09148 * numeric_value + 2.152, 2)
                    ELSE NULL::DOUBLE
                END AS hba1c_pct,
                CASE
                    WHEN raw_patient IS NULL OR raw_date IS NULL OR loinc_code IS NULL OR raw_value IS NULL
                        THEN 'MISSING_MANDATORY_FIELD'
                    WHEN obs_date IS NULL
                         OR obs_date < DATE '1900-01-01'
                         OR obs_date > DATE '{today.isoformat()}'
                        THEN 'INVALID_OBSERVATION_DATE'
                    WHEN patient_pseudonym IS NULL
                        THEN 'UNKNOWN_PATIENT_REFERENCE'
                    WHEN loinc_code = '{HBA1C_LOINC_CODE}' AND numeric_value IS NULL
                        THEN 'NON_NUMERIC_HBA1C_VALUE'
                    WHEN loinc_code = '{HBA1C_LOINC_CODE}'
                         AND LOWER(COALESCE(raw_unit, '')) NOT IN ('%', 'percent', 'pct', 'mmol/mol', 'mmol / mol')
                        THEN 'UNSUPPORTED_HBA1C_UNIT'
                    WHEN loinc_code = '{HBA1C_LOINC_CODE}' AND (
                        (
                            CASE
                                WHEN LOWER(COALESCE(raw_unit, '')) IN ('%', 'percent', 'pct') THEN ROUND(numeric_value, 2)
                                ELSE ROUND(0.09148 * numeric_value + 2.152, 2)
                            END
                        ) < 2.0 OR (
                            CASE
                                WHEN LOWER(COALESCE(raw_unit, '')) IN ('%', 'percent', 'pct') THEN ROUND(numeric_value, 2)
                                ELSE ROUND(0.09148 * numeric_value + 2.152, 2)
                            END
                        ) > 25.0
                    ) THEN 'IMPLAUSIBLE_HBA1C_VALUE'
                    ELSE NULL
                END AS base_reason
            FROM temp._eval_observations
            """
        )

        conn.execute("DROP TABLE IF EXISTS temp._dedup_observations")
        conn.execute(
            """
            CREATE TEMP TABLE _dedup_observations AS
            SELECT
                *,
                CASE
                    WHEN base_reason IS NOT NULL THEN base_reason
                    WHEN ROW_NUMBER() OVER (
                        PARTITION BY patient_pseudonym, raw_date, COALESCE(encounter_id, ''), loinc_code, COALESCE(raw_value, ''), COALESCE(raw_unit, '')
                        ORDER BY row_num
                    ) > 1 THEN 'DUPLICATE_OBSERVATION_RECORD'
                    ELSE NULL
                END AS final_reason
            FROM temp._norm_observations
            """
        )

        rejection_events: List[Tuple[str, str, str, int]] = []
        for reason, cnt in conn.execute(
            "SELECT final_reason, COUNT(*) FROM temp._dedup_observations WHERE final_reason IS NOT NULL GROUP BY final_reason"
        ).fetchall():
            c = int(cnt)
            metrics.rows_rejected += c
            if reason == "MISSING_MANDATORY_FIELD":
                metrics.missing_values += c
                rejection_events.append((csv_path.name, "validation", reason, c))
            elif reason == "INVALID_OBSERVATION_DATE":
                metrics.invalid_dates += c
                rejection_events.append((csv_path.name, "normalization", reason, c))
            elif reason == "UNKNOWN_PATIENT_REFERENCE":
                metrics.unknown_patient_refs += c
                rejection_events.append((csv_path.name, "referential_integrity", reason, c))
            elif reason in ("UNSUPPORTED_HBA1C_UNIT", "NON_NUMERIC_HBA1C_VALUE", "IMPLAUSIBLE_HBA1C_VALUE"):
                metrics.unsupported_units += c
                rejection_events.append((csv_path.name, "lab_normalization", reason, c))
            elif reason == "DUPLICATE_OBSERVATION_RECORD":
                metrics.duplicate_rows += c
                rejection_events.append((csv_path.name, "deduplication", reason, c))

        # Preserve original value & unit for quarantined HbA1c unit/value failures in restricted audit storage (no PII)
        quarantined_rows = conn.execute(
            """
            SELECT final_reason, raw_value, raw_unit
            FROM temp._dedup_observations
            WHERE final_reason IN ('UNSUPPORTED_HBA1C_UNIT', 'NON_NUMERIC_HBA1C_VALUE', 'IMPLAUSIBLE_HBA1C_VALUE')
            LIMIT 5000
            """
        ).fetchall()
        if quarantined_rows:
            now_ts = datetime.now(timezone.utc)
            conn.executemany(
                """
                INSERT INTO restricted_audit_quarantine (
                    quarantine_id, run_id, source_file, processing_stage,
                    reason_code, original_value, original_unit, recorded_at
                ) VALUES (?, ?, ?, 'lab_normalization', ?, ?, ?, ?)
                """,
                [
                    (
                        f"{run_id}-Q-{i:05d}",
                        run_id,
                        csv_path.name,
                        r_code,
                        r_val,
                        r_unit,
                        now_ts,
                    )
                    for i, (r_code, r_val, r_unit) in enumerate(quarantined_rows)
                ],
            )

        conn.execute(
            """
            INSERT INTO observations_standardized (
                observation_pk, patient_pseudonym, observation_date,
                loinc_code, description, numeric_value, text_value,
                unit, is_hba1c, hba1c_pct, normalization_status, run_id
            )
            SELECT
                md5(patient_pseudonym || '|' || raw_date || '|' || COALESCE(encounter_id, '') || '|' || loinc_code || '|' || COALESCE(raw_value, '') || '|' || COALESCE(raw_unit, '')),
                patient_pseudonym,
                obs_date,
                loinc_code,
                description,
                numeric_value,
                CASE WHEN numeric_value IS NULL THEN raw_value ELSE NULL END,
                CASE WHEN is_hba1c THEN '%' ELSE raw_unit END,
                is_hba1c,
                hba1c_pct,
                CASE
                    WHEN NOT is_hba1c THEN 'standard_observation'
                    WHEN LOWER(COALESCE(raw_unit, '')) IN ('mmol/mol', 'mmol / mol') THEN 'converted_ifcc_mmol_mol'
                    ELSE 'direct_percent'
                END,
                ?
            FROM temp._dedup_observations
            WHERE final_reason IS NULL
            """,
            [run_id],
        )

        metrics.rows_accepted = int(
            conn.execute("SELECT COUNT(*) FROM temp._dedup_observations WHERE final_reason IS NULL").fetchone()[0]
        )
        metrics.normalized_records = int(
            conn.execute(
                "SELECT COUNT(*) FROM observations_standardized WHERE run_id = ? AND is_hba1c = TRUE",
                [run_id],
            ).fetchone()[0]
        )

        conn.execute("DROP TABLE IF EXISTS temp._stg_observations")
        conn.execute("DROP TABLE IF EXISTS temp._eval_observations")
        conn.execute("DROP TABLE IF EXISTS temp._norm_observations")
        conn.execute("DROP TABLE IF EXISTS temp._dedup_observations")
        return metrics, rejection_events
