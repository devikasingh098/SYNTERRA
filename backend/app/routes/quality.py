"""Data quality and privacy audit API routes."""

from fastapi import APIRouter, Request

from app.schemas.pipeline import PrivacyReportResponse, QualityReportResponse

quality_router = APIRouter(prefix="/api/v1/quality", tags=["Data Quality"])
privacy_router = APIRouter(prefix="/api/v1/privacy", tags=["Privacy"])


@quality_router.get(
    "/report",
    response_model=QualityReportResponse,
    summary="Latest pipeline data quality, normalization, and rejection metrics",
)
def get_quality_report(request: Request) -> QualityReportResponse:
    """Return authentic DuckDB quality and rejection audit counts."""
    return request.app.state.quality_service.get_quality_report()


@privacy_router.get(
    "/report",
    response_model=PrivacyReportResponse,
    summary="Pseudonymization status, identifier removal, and suppression policy",
)
def get_privacy_report(request: Request) -> PrivacyReportResponse:
    """Return real pseudonymization verification and suppression policy state."""
    return request.app.state.quality_service.get_privacy_report()
