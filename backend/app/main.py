"""SYNTERRA FastAPI application entrypoint."""

from contextlib import asynccontextmanager
import logging
import time
import uuid
from typing import AsyncIterator, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.agent.executor import ResearchAgentExecutor
from app.agent.planner import ResearchAgentPlanner
from app.config import Settings, get_settings
from app.database import DuckDBManager
from app.logging_config import configure_logging
from app.pipeline.engine import ClinicalPipelineEngine
from app.routes.agent import router as agent_router
from app.routes.health import router as health_router
from app.routes.pipeline import router as pipeline_router
from app.routes.quality import privacy_router, quality_router
from app.routes.query import router as query_router
from app.routes.system import router as system_router
from app.schemas.system import ErrorResponse
from app.services.health_service import HealthService
from app.services.quality_service import QualityAndPrivacyService
from app.services.query_service import ResearchQueryService
from app.services.system_service import SystemService

logger = logging.getLogger("synterra.api")


def create_app(settings_override: Optional[Settings] = None) -> FastAPI:
    """Application factory creating a configured SYNTERRA FastAPI instance."""
    settings = settings_override or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        start_time = time.monotonic()
        db_manager = DuckDBManager(db_path=settings.duckdb_path)
        db_manager.connect()

        application.state.settings = settings
        application.state.db_manager = db_manager
        application.state.health_service = HealthService(
            settings=settings,
            db_manager=db_manager,
            start_time=start_time,
        )
        application.state.system_service = SystemService(
            settings=settings,
            db_manager=db_manager,
        )
        application.state.pipeline_engine = ClinicalPipelineEngine(
            settings=settings,
            db_manager=db_manager,
        )
        application.state.quality_service = QualityAndPrivacyService(
            settings=settings,
            db_manager=db_manager,
        )
        application.state.query_service = ResearchQueryService(
            settings=settings,
            db_manager=db_manager,
        )
        application.state.agent_planner = ResearchAgentPlanner(
            db_manager=db_manager,
            min_cell_size=settings.privacy_min_cell_size,
        )
        application.state.agent_executor = ResearchAgentExecutor(
            settings=settings,
            db_manager=db_manager,
        )

        logger.info(
            "SYNTERRA backend started",
            extra={
                "extra_fields": {
                    "env": settings.env,
                    "version": settings.app_version,
                    "duckdb_mode": "in_memory" if settings.duckdb_path == ":memory:" else "file_backed",
                    "min_cell_size": settings.privacy_min_cell_size,
                }
            },
        )
        try:
            yield
        finally:
            db_manager.close()
            logger.info("SYNTERRA backend shut down cleanly")

    app = FastAPI(
        title="SYNTERRA Clinical Research Data Infrastructure API",
        version=settings.app_version,
        description=(
            "Standardized, privacy-preserving clinical research data infrastructure "
            "backed by DuckDB."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Request-ID", "X-Admin-Key"],
    )

    @app.middleware("http")
    async def request_logging_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        started = time.perf_counter()

        response = await call_next(request)
        duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
        response.headers["X-Request-ID"] = request_id

        logger.info(
            "HTTP request completed",
            extra={
                "extra_fields": {
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                }
            },
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=422,
            content=ErrorResponse(
                error="validation_error",
                detail="Request parameters failed validation.",
                request_id=request_id,
            ).model_dump(),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.error(
            "Unhandled server error",
            exc_info=exc,
            extra={"extra_fields": {"request_id": request_id, "path": request.url.path}},
        )
        return JSONResponse(
            status_code=500,
            content=ErrorResponse(
                error="internal_server_error",
                detail="An unexpected internal error occurred.",
                request_id=request_id,
            ).model_dump(),
        )

    app.include_router(health_router)
    app.include_router(system_router)
    app.include_router(pipeline_router)
    app.include_router(quality_router)
    app.include_router(privacy_router)
    app.include_router(query_router)
    app.include_router(agent_router)
    return app


app = create_app()
