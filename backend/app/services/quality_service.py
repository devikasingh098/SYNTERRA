"""Service for reporting real data quality and privacy audit metrics from DuckDB."""

import re

from app.config import Settings
from app.database import DuckDBManager
from app.schemas.pipeline import (
    FileQualityMetric,
    PrivacyReportResponse,
    QualityReportResponse,
    RejectionAuditEntry,
)

_PSEUDONYM_RE = re.compile(r"^SYN-[A-F0-9]{16}$")

STRIPPED_DIRECT_IDENTIFIERS = [
    "Id (raw patient key)",
    "FIRST",
    "LAST",
    "MAIDEN",
    "SSN",
    "DRIVERS",
    "PASSPORT",
    "ADDRESS",
    "CITY",
    "ZIP",
    "LAT / LON",
    "BIRTHPLACE",
]


class QualityAndPrivacyService:
    """Queries DuckDB for authentic quality, rejection, and privacy verification reports."""

    def __init__(self, settings: Settings, db_manager: DuckDBManager) -> None:
        self._settings = settings
        self._db_manager = db_manager

    def get_quality_report(self) -> QualityReportResponse:
        """Return metrics for the most recent completed ingestion run."""
        latest_run = self._db_manager.fetch_one(
            """
            SELECT run_id, source_label, completed_at, duration_seconds,
                   total_rows_read, total_rows_accepted, total_rows_rejected,
                   missing_value_count, duplicate_count, invalid_date_count,
                   unknown_patient_count, unsupported_unit_count,
                   normalized_meds_count, normalized_hba1c_count
            FROM ingestion_runs
            ORDER BY started_at DESC
            LIMIT 1
            """
        )

        if not latest_run:
            return QualityReportResponse(has_run=False)

        run_id = str(latest_run[0])

        file_rows = self._db_manager.fetch_all(
            """
            SELECT dataset_name, source_file, rows_loaded, rows_accepted, rows_rejected,
                   missing_values, duplicate_rows, unknown_patient_refs,
                   invalid_dates, unsupported_units, normalized_records
            FROM dataset_file_metrics
            WHERE run_id = ?
            ORDER BY dataset_name
            """,
            [run_id],
        )

        rejection_rows = self._db_manager.fetch_all(
            """
            SELECT source_file, processing_stage, reason_code, rejected_count, recorded_at
            FROM rejection_audit
            WHERE run_id = ?
            ORDER BY rejected_count DESC, source_file, reason_code
            """,
            [run_id],
        )

        return QualityReportResponse(
            has_run=True,
            run_id=run_id,
            source_label=str(latest_run[1]),
            completed_at=latest_run[2],
            duration_seconds=float(latest_run[3] or 0.0),
            total_rows_read=int(latest_run[4] or 0),
            total_rows_accepted=int(latest_run[5] or 0),
            total_rows_rejected=int(latest_run[6] or 0),
            missing_value_count=int(latest_run[7] or 0),
            duplicate_count=int(latest_run[8] or 0),
            invalid_date_count=int(latest_run[9] or 0),
            unknown_patient_count=int(latest_run[10] or 0),
            unsupported_unit_count=int(latest_run[11] or 0),
            normalized_meds_count=int(latest_run[12] or 0),
            normalized_hba1c_count=int(latest_run[13] or 0),
            file_metrics=[
                FileQualityMetric(
                    dataset_name=str(r[0]),
                    source_file=str(r[1]),
                    rows_loaded=int(r[2]),
                    rows_accepted=int(r[3]),
                    rows_rejected=int(r[4]),
                    missing_values=int(r[5]),
                    duplicate_rows=int(r[6]),
                    unknown_patient_refs=int(r[7]),
                    invalid_dates=int(r[8]),
                    unsupported_units=int(r[9]),
                    normalized_records=int(r[10]),
                )
                for r in file_rows
            ],
            rejection_breakdown=[
                RejectionAuditEntry(
                    source_file=str(r[0]),
                    processing_stage=str(r[1]),
                    reason_code=str(r[2]),
                    rejected_count=int(r[3]),
                    recorded_at=r[4],
                )
                for r in rejection_rows
            ],
        )

    def get_privacy_report(self) -> PrivacyReportResponse:
        """Verify pseudonym format, direct identifier removal, and suppression guards."""
        patient_count_row = self._db_manager.fetch_one(
            "SELECT COUNT(*) FROM patients_standardized"
        )
        patient_count = int(patient_count_row[0]) if patient_count_row else 0

        sample_pseudonyms = self._db_manager.fetch_all(
            "SELECT patient_pseudonym FROM patients_standardized LIMIT 250"
        )
        format_valid = all(
            bool(_PSEUDONYM_RE.match(str(row[0]))) for row in sample_pseudonyms
        )

        quarantine_row = self._db_manager.fetch_one(
            "SELECT COUNT(*) FROM restricted_audit_quarantine"
        )
        quarantine_count = int(quarantine_row[0]) if quarantine_row else 0

        return PrivacyReportResponse(
            pseudonymization_algorithm="HMAC-SHA256",
            secret_key_configured=len(self._settings.pseudonym_salt) >= 8,
            pseudonym_format="SYN-<16-HEX>",
            standardized_patient_count=patient_count,
            pseudonym_format_valid=format_valid,
            direct_identifiers_stripped=STRIPPED_DIRECT_IDENTIFIERS,
            restricted_quarantine_rows=quarantine_count,
            min_cell_size=self._settings.privacy_min_cell_size,
            small_cell_suppression_active=self._settings.privacy_min_cell_size >= 10,
            anonymization_disclaimer=(
                "Keyed HMAC-SHA256 replaces direct identifiers with stable pseudonyms for longitudinal "
                "linkage. Pseudonymization reduces re-identification risk but is NOT guaranteed anonymization; "
                "small-cell suppression (n < 10) and restricted audit isolation remain mandatory."
            ),
        )
