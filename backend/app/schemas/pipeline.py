"""Pydantic schemas for pipeline ingestion, quality reporting, privacy, and cohort queries."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class DirectoryValidationRequest(BaseModel):
    """Input directory request payload."""

    input_dir: str = Field(..., min_length=1, description="Server-side folder path containing the 4 CSVs")


class FileInspectionInfo(BaseModel):
    """Inspected metadata for a single source CSV file."""

    dataset_name: str
    filename: str
    size_bytes: int = Field(ge=0)
    columns: List[str]


class DirectoryValidationResponse(BaseModel):
    """Result of validating an external dataset folder."""

    valid: bool
    input_dir: str
    files: List[FileInspectionInfo]


class FileQualityMetric(BaseModel):
    """Per-file quality and normalization metrics from DuckDB."""

    dataset_name: str
    source_file: str
    rows_loaded: int = Field(ge=0)
    rows_accepted: int = Field(ge=0)
    rows_rejected: int = Field(ge=0)
    missing_values: int = Field(ge=0)
    duplicate_rows: int = Field(ge=0)
    unknown_patient_refs: int = Field(ge=0)
    invalid_dates: int = Field(ge=0)
    unsupported_units: int = Field(ge=0)
    normalized_records: int = Field(ge=0)


class RejectionAuditEntry(BaseModel):
    """Aggregated rejection audit entry without any patient identifiers."""

    source_file: str
    processing_stage: str
    reason_code: str
    rejected_count: int = Field(ge=0)
    recorded_at: datetime


class QualityReportResponse(BaseModel):
    """Real data quality report queried from DuckDB."""

    has_run: bool
    run_id: Optional[str] = None
    source_label: Optional[str] = None
    completed_at: Optional[datetime] = None
    duration_seconds: float = 0.0
    total_rows_read: int = 0
    total_rows_accepted: int = 0
    total_rows_rejected: int = 0
    missing_value_count: int = 0
    duplicate_count: int = 0
    invalid_date_count: int = 0
    unknown_patient_count: int = 0
    unsupported_unit_count: int = 0
    normalized_meds_count: int = 0
    normalized_hba1c_count: int = 0
    file_metrics: List[FileQualityMetric] = []
    rejection_breakdown: List[RejectionAuditEntry] = []


class PipelineRunResponse(BaseModel):
    """Response returned after triggering an ingestion run."""

    run_id: str
    source_label: str
    status: str
    duration_seconds: float
    total_rows_read: int
    total_rows_accepted: int
    total_rows_rejected: int
    normalized_meds_count: int
    normalized_hba1c_count: int
    file_metrics: List[FileQualityMetric]


class PrivacyReportResponse(BaseModel):
    """Real privacy posture, pseudonymization verification, and policy status."""

    pseudonymization_algorithm: str
    secret_key_configured: bool
    pseudonym_format: str
    standardized_patient_count: int = Field(ge=0)
    pseudonym_format_valid: bool
    direct_identifiers_stripped: List[str]
    restricted_quarantine_rows: int = Field(ge=0)
    min_cell_size: int = Field(ge=10)
    small_cell_suppression_active: bool
    anonymization_disclaimer: str


class SuppressedCountValue(BaseModel):
    """Privacy-checked aggregate count."""

    value: Optional[int]
    suppressed: bool
    display: str


class CohortDimensionRow(BaseModel):
    """Grouped cohort count row with small-cell suppression enforced."""

    label: str
    code: Optional[str] = None
    patient_count: SuppressedCountValue
    record_count: SuppressedCountValue


class DiabetesMetforminResearchResult(BaseModel):
    """Dynamic DuckDB calculation for the primary diabetes + metformin + HbA1c cohort question."""

    question: str
    t2d_snomed_code: str = "44054006"
    hba1c_loinc_code: str = "4548-4"
    hba1c_threshold_pct: float = 5.7
    min_age_years: int = 18
    t2d_patients: SuppressedCountValue
    adult_t2d_metformin_patients: SuppressedCountValue
    elevated_hba1c_after_metformin_patients: SuppressedCountValue


class DateShiftVerificationResponse(BaseModel):
    """Result of verifying research-question invariance under per-patient constant date shifting."""

    has_data: bool
    invariant: bool
    shift_strategy: str
    unshifted_count: SuppressedCountValue
    shifted_count: SuppressedCountValue
    patients_checked: int = Field(ge=0)


class ResearchSummaryResponse(BaseModel):
    """Real clinical research overview computed via DuckDB with k>=10 suppression."""

    has_data: bool
    min_cell_size: int
    patient_count: SuppressedCountValue
    condition_record_count: SuppressedCountValue
    medication_record_count: SuppressedCountValue
    observation_record_count: SuppressedCountValue
    hba1c_observation_count: SuppressedCountValue
    hba1c_mean_pct: Optional[float] = None
    research_question: Optional[DiabetesMetforminResearchResult] = None
    hba1c_bands: List[CohortDimensionRow] = []
    top_conditions: List[CohortDimensionRow] = []
    top_medications: List[CohortDimensionRow] = []


class CohortQueryRequest(BaseModel):
    """Privacy-guarded aggregate cohort query request."""

    condition_keyword: Optional[str] = Field(default=None, max_length=100)
    medication_generic: Optional[str] = Field(default=None, max_length=100)
    gender: Optional[str] = Field(default=None, max_length=20)
    hba1c_min: Optional[float] = Field(default=None, ge=0.0, le=30.0)
    hba1c_max: Optional[float] = Field(default=None, ge=0.0, le=30.0)
    group_by: str = Field(default="hba1c_band")
    patient_pseudonym: Optional[str] = Field(default=None)
    include_patient_ids: bool = Field(default=False)
    limit: int = Field(default=20, ge=1, le=100)


class CohortQueryResponse(BaseModel):
    """Aggregate query response with small-cell suppression applied."""

    group_by: str
    min_cell_size: int
    total_matching_patients: SuppressedCountValue
    suppressed_bucket_count: int = Field(ge=0)
    buckets: List[CohortDimensionRow]
