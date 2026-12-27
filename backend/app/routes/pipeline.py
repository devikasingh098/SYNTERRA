"""Pipeline directory validation and ingestion execution API routes."""

from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.security.auth import require_admin_key

from app.pipeline.contracts import SYNTHETIC_DATASET_CONTRACTS, InputDirectoryValidationError, validate_input_directory
from app.pipeline.engine import _read_csv_header_map
from app.schemas.pipeline import (
    DirectoryValidationRequest,
    DirectoryValidationResponse,
    FileInspectionInfo,
    FileQualityMetric,
    PipelineRunResponse,
)

router = APIRouter(prefix="/api/v1/pipeline", tags=["Pipeline"])


@router.post(
    "/validate-dir",
    response_model=DirectoryValidationResponse,
    summary="Validate an external CSV dataset directory",
    dependencies=[Depends(require_admin_key)],
)
def validate_dataset_directory(payload: DirectoryValidationRequest) -> DirectoryValidationResponse:
    """Inspect a server-side dataset folder without ingesting or exposing patient rows."""
    try:
        resolved = validate_input_directory(payload.input_dir)
    except InputDirectoryValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    files_info = []
    for contract in SYNTHETIC_DATASET_CONTRACTS:
        file_path = resolved[contract.dataset_name]
        try:
            header_map = _read_csv_header_map(file_path)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        files_info.append(
            FileInspectionInfo(
                dataset_name=contract.dataset_name,
                filename=contract.filename,
                size_bytes=file_path.stat().st_size,
                columns=list(header_map.values()),
            )
        )

    return DirectoryValidationResponse(
        valid=True,
        input_dir=str(Path(payload.input_dir).expanduser().resolve()),
        files=files_info,
    )


@router.post(
    "/ingest",
    response_model=PipelineRunResponse,
    summary="Run full streaming clinical CSV ingestion and normalization",
    dependencies=[Depends(require_admin_key)],
)
def run_ingestion_pipeline(
    request: Request,
    payload: DirectoryValidationRequest,
) -> PipelineRunResponse:
    """Execute the end-to-end DuckDB ingestion pipeline on the given folder."""
    pipeline_engine = request.app.state.pipeline_engine
    try:
        result = pipeline_engine.run(payload.input_dir)
    except (InputDirectoryValidationError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return PipelineRunResponse(
        run_id=result.run_id,
        source_label=result.source_label,
        status=result.status,
        duration_seconds=result.duration_seconds,
        total_rows_read=result.total_rows_read,
        total_rows_accepted=result.total_rows_accepted,
        total_rows_rejected=result.total_rows_rejected,
        normalized_meds_count=result.normalized_meds_count,
        normalized_hba1c_count=result.normalized_hba1c_count,
        file_metrics=[
            FileQualityMetric(
                dataset_name=m.dataset_name,
                source_file=m.source_file,
                rows_loaded=m.rows_loaded,
                rows_accepted=m.rows_accepted,
                rows_rejected=m.rows_rejected,
                missing_values=m.missing_values,
                duplicate_rows=m.duplicate_rows,
                unknown_patient_refs=m.unknown_patient_refs,
                invalid_dates=m.invalid_dates,
                unsupported_units=m.unsupported_units,
                normalized_records=m.normalized_records,
            )
            for m in result.file_metrics
        ],
    )
