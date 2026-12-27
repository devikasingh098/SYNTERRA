"""System metadata and workspace overview API routes."""

from fastapi import APIRouter, Request

from app.schemas.system import SystemOverviewResponse

router = APIRouter(prefix="/api/v1/system", tags=["System"])


@router.get(
    "/overview",
    response_model=SystemOverviewResponse,
    summary="Workspace overview and dataset readiness",
)
def get_system_overview(request: Request) -> SystemOverviewResponse:
    """Return current DuckDB metadata state, privacy threshold, and dataset contracts."""
    system_service = request.app.state.system_service
    return system_service.get_overview()
