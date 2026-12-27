"""Health-check API routes."""

import time
from fastapi import APIRouter, Request, Response, status

from app.schemas.health import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse, summary="Backend health check")
def get_root_health(request: Request, response: Response) -> HealthResponse:
    """Return runtime, DuckDB, and privacy guard readiness."""
    health_service = request.app.state.health_service
    payload = health_service.get_health(time.monotonic())
    if payload.status != "healthy":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return payload


@router.get("/api/v1/health", response_model=HealthResponse, summary="Versioned API health check")
def get_api_health(request: Request, response: Response) -> HealthResponse:
    """Return versioned health check payload for frontend connectivity checks."""
    health_service = request.app.state.health_service
    payload = health_service.get_health(time.monotonic())
    if payload.status != "healthy":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return payload
