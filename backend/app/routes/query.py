"""Privacy-preserving research query and date-shift invariance API routes."""

from fastapi import APIRouter, HTTPException, Request, status

from app.schemas.pipeline import (
    CohortQueryRequest,
    CohortQueryResponse,
    DateShiftVerificationResponse,
    ResearchSummaryResponse,
)
from app.services.query_service import PrivacyViolationError

router = APIRouter(prefix="/api/v1/query", tags=["Research Query"])


@router.get(
    "/summary",
    response_model=ResearchSummaryResponse,
    summary="Research cohort overview and diabetes/metformin/HbA1c answer",
)
def get_research_summary(request: Request) -> ResearchSummaryResponse:
    """Compute real aggregate research metrics from standardized DuckDB tables."""
    return request.app.state.query_service.get_research_summary()


@router.post(
    "/cohort",
    response_model=CohortQueryResponse,
    summary="Execute privacy-guarded aggregate cohort query (n >= 10)",
)
def run_cohort_query(request: Request, payload: CohortQueryRequest) -> CohortQueryResponse:
    """Run an aggregate cohort query, suppressing cells < 10 and blocking individual isolation."""
    try:
        return request.app.state.query_service.run_cohort_query(payload)
    except PrivacyViolationError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get(
    "/date-shift-verification",
    response_model=DateShiftVerificationResponse,
    summary="Verify research-question invariance under per-patient date shifting",
)
def get_date_shift_verification(request: Request) -> DateShiftVerificationResponse:
    """Compare unshifted vs per-patient date-shifted research cohort counts."""
    return request.app.state.query_service.verify_date_shift_invariance()
