"""Clinical Research Intelligence Agent API routes."""

from typing import List
from fastapi import APIRouter, HTTPException, Request, Response, status

from app.agent.concept_catalog import ClinicalConceptCatalog
from app.agent.executor import AgentExecutionError
from app.schemas.agent import (
    AgentAskRequest,
    AgentAskResponse,
    AgentExecuteRequest,
    AgentExecutionResult,
    AgentPlanRequest,
    CompareSessionsRequest,
    CompareSessionsResponse,
    ConceptCatalogResponse,
    ReproduceSessionResponse,
    ResearchQueryPlan,
    ResearchSessionRecord,
    SaveSessionRequest,
)

router = APIRouter(prefix="/api/v1/agent", tags=["Research Agent"])


@router.get(
    "/concepts",
    response_model=ConceptCatalogResponse,
    summary="Inspect auditable clinical concept catalog and ontology coverage",
)
def get_concept_catalog(request: Request) -> ConceptCatalogResponse:
    """Return dataset-grounded clinical concepts with suppressed counts."""
    catalog = ClinicalConceptCatalog(request.app.state.db_manager)
    min_cell = request.app.state.settings.privacy_min_cell_size
    return ConceptCatalogResponse(**catalog.build_catalog_summary(min_cell_size=min_cell))


@router.post(
    "/plan",
    response_model=ResearchQueryPlan,
    summary="Translate a natural-language research question into an auditable query plan",
)
def create_research_plan(request: Request, payload: AgentPlanRequest) -> ResearchQueryPlan:
    """Detect intent, extract clinical concepts, enforce security/privacy guards, and return plan."""
    planner = request.app.state.agent_planner
    return planner.build_plan(
        payload.question,
        session_id=payload.session_id,
        parent_session_id=payload.parent_session_id,
    )


@router.post(
    "/execute",
    response_model=AgentExecutionResult,
    summary="Validate and execute a structured ResearchQueryPlan against DuckDB",
)
def execute_research_plan(request: Request, payload: AgentExecuteRequest) -> AgentExecutionResult:
    """Execute a validated query plan with privacy suppression and methodology explanation."""
    executor = request.app.state.agent_executor
    try:
        return executor.execute_plan(
            payload.plan,
            title=payload.title,
            save_session=payload.save_session,
        )
    except AgentExecutionError as exc:
        code = (
            status.HTTP_403_FORBIDDEN
            if payload.plan.status in ("rejected_privacy", "rejected_security")
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=code, detail=str(exc)) from exc


@router.post(
    "/ask",
    response_model=AgentAskResponse,
    summary="Plan and optionally execute a natural-language clinical research question",
)
def ask_research_agent(request: Request, payload: AgentAskRequest) -> AgentAskResponse:
    """Build a structured plan and execute it when unambiguous, safe, and auto_execute=True."""
    planner = request.app.state.agent_planner
    executor = request.app.state.agent_executor
    plan = planner.build_plan(
        payload.question,
        parent_session_id=payload.parent_session_id,
    )
    if plan.status in ("rejected_privacy", "rejected_security"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=plan.rejection_or_unsupported_reason or "Request blocked by security/privacy policy.",
        )

    execution = None
    if payload.auto_execute and plan.status == "ready":
        execution = executor.execute_plan(plan, save_session=payload.save_session)

    return AgentAskResponse(plan=plan, execution=execution)


@router.get(
    "/sessions",
    response_model=List[ResearchSessionRecord],
    summary="List recent and saved research agent sessions",
)
def list_research_sessions(request: Request, limit: int = 25) -> List[ResearchSessionRecord]:
    """Return persisted aggregate-only research sessions."""
    safe_limit = max(1, min(limit, 50))
    return request.app.state.agent_executor.list_sessions(limit=safe_limit)


@router.post(
    "/sessions/{session_id}/save",
    response_model=ResearchSessionRecord,
    summary="Save or rename a research agent session",
)
def save_research_session(
    request: Request,
    session_id: str,
    payload: SaveSessionRequest,
) -> ResearchSessionRecord:
    """Bookmark or unbookmark a research session."""
    updated = request.app.state.agent_executor.update_session_save_state(
        session_id,
        saved=payload.saved,
        title=payload.title,
    )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research session not found.")
    return updated


@router.post(
    "/compare",
    response_model=CompareSessionsResponse,
    summary="Compare aggregate cohort sizes across multiple research sessions",
)
def compare_research_sessions(
    request: Request,
    payload: CompareSessionsRequest,
) -> CompareSessionsResponse:
    """Compare aggregate suppressed counts across saved/executed sessions."""
    return request.app.state.agent_executor.compare_sessions(payload.session_ids)


@router.get(
    "/sessions/{session_id}/export",
    summary="Export permitted aggregate-only CSV summary for a research session",
)
def export_research_session(request: Request, session_id: str) -> Response:
    """Return a sanitized aggregate-only CSV download (never patient-level records)."""
    csv_text = request.app.state.agent_executor.export_session_aggregate_csv(session_id)
    if csv_text is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Executed research session not found.")
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="synterra-{session_id}-aggregate.csv"'},
    )


@router.post(
    "/sessions/{session_id}/reproduce",
    response_model=ReproduceSessionResponse,
    summary="Re-execute a saved research session and verify dataset fingerprint & count parity",
)
def reproduce_research_session(request: Request, session_id: str) -> ReproduceSessionResponse:
    """Re-run a persisted session's plan against the current dataset snapshot."""
    reproduced = request.app.state.agent_executor.reproduce_session(session_id)
    if not reproduced:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research session not found.")
    return reproduced
