"""CLI entrypoint for SYNTERRA clinical data ingestion pipeline.

Usage:
    python -m app.pipeline.run --input-dir "PATH_TO_DATA_FOLDER"
"""

import argparse
from dataclasses import asdict
import json
import sys

from app.config import get_settings
from app.database import DuckDBManager
from app.logging_config import configure_logging
from app.pipeline.contracts import InputDirectoryValidationError
from app.pipeline.engine import ClinicalPipelineEngine


def build_arg_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser for batch clinical ingestion."""
    parser = argparse.ArgumentParser(
        prog="python -m app.pipeline.run",
        description="SYNTERRA streaming clinical CSV ingestion and normalization pipeline.",
    )
    parser.add_argument(
        "--input-dir",
        required=True,
        help="Path to directory containing patients.csv, conditions.csv, medications.csv, observations.csv",
    )
    parser.add_argument(
        "--db-path",
        default=None,
        help="Optional override for DuckDB file path (defaults to SYNTERRA_DUCKDB_PATH).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit pipeline execution summary as JSON.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Execute the clinical data pipeline from CLI arguments."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level)
    db_path = args.db_path or settings.duckdb_path
    db_manager = DuckDBManager(db_path=db_path)

    try:
        db_manager.connect()
        engine = ClinicalPipelineEngine(settings=settings, db_manager=db_manager)
        result = engine.run(args.input_dir)
    except (InputDirectoryValidationError, ValueError) as exc:
        print(f"[SYNTERRA PIPELINE ERROR] {exc}", file=sys.stderr)
        return 2
    finally:
        db_manager.close()

    if args.json:
        print(json.dumps(asdict(result), indent=2))
    else:
        print(f"SYNTERRA Pipeline Run: {result.run_id} ({result.status})")
        print(f"Source: {result.source_label} | Duration: {result.duration_seconds}s")
        print(
            f"Totals -> Read: {result.total_rows_read:,} | "
            f"Accepted: {result.total_rows_accepted:,} | "
            f"Rejected: {result.total_rows_rejected:,}"
        )
        print(
            f"Normalizations -> Medications: {result.normalized_meds_count:,} | "
            f"HbA1c (LOINC 4548-4): {result.normalized_hba1c_count:,}"
        )
        for m in result.file_metrics:
            print(
                f"  - {m.source_file}: read={m.rows_loaded:,}, "
                f"accepted={m.rows_accepted:,}, rejected={m.rows_rejected:,} "
                f"(missing={m.missing_values:,}, dup={m.duplicate_rows:,}, "
                f"unknown_patient={m.unknown_patient_refs:,}, bad_date={m.invalid_dates:,}, "
                f"bad_unit={m.unsupported_units:,})"
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
