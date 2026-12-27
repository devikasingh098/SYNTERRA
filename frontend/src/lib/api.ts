import type {
  AgentAskResponse,
  AgentExecutionResult,
  CohortQueryRequest,
  CohortQueryResponse,
  CompareSessionsResponse,
  ConceptCatalogResponse,
  DateShiftVerificationResponse,
  DirectoryValidationResponse,
  HealthResponse,
  PipelineRunResponse,
  PrivacyReportResponse,
  QualityReportResponse,
  ReproduceSessionResponse,
  ResearchQueryPlan,
  ResearchSessionRecord,
  ResearchSummaryResponse,
  SystemOverviewResponse,
} from "./types";

const RAW_API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "";
const API_BASE = RAW_API_BASE.replace(/\/+$/, "");

export class ApiClientError extends Error {
  readonly statusCode: number;

  constructor(message: string, statusCode = 0) {
    super(message);
    this.name = "ApiClientError";
    this.statusCode = statusCode;
  }
}

async function requestJson<T>(
  path: string,
  options: { method?: "GET" | "POST"; body?: unknown; signal?: AbortSignal } = {},
): Promise<T> {
  const url = `${API_BASE}${path}`;
  let response: Response;

  try {
    response = await fetch(url, {
      method: options.method ?? "GET",
      headers: {
        Accept: "application/json",
        ...(options.body !== undefined ? { "Content-Type": "application/json" } : {}),
      },
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new ApiClientError(
      "Unable to reach SYNTERRA backend API. Verify the FastAPI server is running.",
      0,
    );
  }

  if (!response.ok) {
    let detail = `Backend returned HTTP ${response.status}`;
    try {
      const errBody = (await response.json()) as { detail?: string };
      if (errBody?.detail) {
        detail = errBody.detail;
      }
    } catch {
      // Ignore non-JSON error bodies
    }
    throw new ApiClientError(detail, response.status);
  }

  return (await response.json()) as T;
}

export async function getApiHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/api/v1/health", { signal });
}

export async function getSystemOverview(
  signal?: AbortSignal,
): Promise<SystemOverviewResponse> {
  return requestJson<SystemOverviewResponse>("/api/v1/system/overview", { signal });
}

export async function getQualityReport(
  signal?: AbortSignal,
): Promise<QualityReportResponse> {
  return requestJson<QualityReportResponse>("/api/v1/quality/report", { signal });
}

export async function getPrivacyReport(
  signal?: AbortSignal,
): Promise<PrivacyReportResponse> {
  return requestJson<PrivacyReportResponse>("/api/v1/privacy/report", { signal });
}

export async function getResearchSummary(
  signal?: AbortSignal,
): Promise<ResearchSummaryResponse> {
  return requestJson<ResearchSummaryResponse>("/api/v1/query/summary", { signal });
}

export async function validateDatasetDirectory(
  inputDir: string,
): Promise<DirectoryValidationResponse> {
  return requestJson<DirectoryValidationResponse>("/api/v1/pipeline/validate-dir", {
    method: "POST",
    body: { input_dir: inputDir },
  });
}

export async function runIngestionPipeline(
  inputDir: string,
): Promise<PipelineRunResponse> {
  return requestJson<PipelineRunResponse>("/api/v1/pipeline/ingest", {
    method: "POST",
    body: { input_dir: inputDir },
  });
}

export async function runCohortQuery(
  payload: CohortQueryRequest,
): Promise<CohortQueryResponse> {
  return requestJson<CohortQueryResponse>("/api/v1/query/cohort", {
    method: "POST",
    body: payload,
  });
}

export async function getDateShiftVerification(
  signal?: AbortSignal,
): Promise<DateShiftVerificationResponse> {
  return requestJson<DateShiftVerificationResponse>(
    "/api/v1/query/date-shift-verification",
    { signal },
  );
}

export async function createAgentPlan(
  question: string,
  parentSessionId?: string | null,
): Promise<ResearchQueryPlan> {
  return requestJson<ResearchQueryPlan>("/api/v1/agent/plan", {
    method: "POST",
    body: {
      question,
      ...(parentSessionId ? { parent_session_id: parentSessionId } : {}),
    },
  });
}

export async function executeAgentPlan(
  plan: ResearchQueryPlan,
  options: { saveSession?: boolean; title?: string } = {},
): Promise<AgentExecutionResult> {
  return requestJson<AgentExecutionResult>("/api/v1/agent/execute", {
    method: "POST",
    body: {
      plan,
      save_session: options.saveSession ?? false,
      ...(options.title ? { title: options.title } : {}),
    },
  });
}

export async function askResearchAgent(
  question: string,
  options: { parentSessionId?: string | null; autoExecute?: boolean; saveSession?: boolean } = {},
): Promise<AgentAskResponse> {
  return requestJson<AgentAskResponse>("/api/v1/agent/ask", {
    method: "POST",
    body: {
      question,
      parent_session_id: options.parentSessionId ?? null,
      auto_execute: options.autoExecute ?? true,
      save_session: options.saveSession ?? false,
    },
  });
}

export async function listAgentSessions(limit = 20): Promise<ResearchSessionRecord[]> {
  return requestJson<ResearchSessionRecord[]>(`/api/v1/agent/sessions?limit=${limit}`);
}

export async function saveAgentSession(
  sessionId: string,
  saved: boolean,
  title?: string,
): Promise<ResearchSessionRecord> {
  return requestJson<ResearchSessionRecord>(`/api/v1/agent/sessions/${sessionId}/save`, {
    method: "POST",
    body: { saved, ...(title ? { title } : {}) },
  });
}

export async function compareAgentSessions(
  sessionIds: string[],
): Promise<CompareSessionsResponse> {
  return requestJson<CompareSessionsResponse>("/api/v1/agent/compare", {
    method: "POST",
    body: { session_ids: sessionIds },
  });
}

export async function getAgentConcepts(): Promise<ConceptCatalogResponse> {
  return requestJson<ConceptCatalogResponse>("/api/v1/agent/concepts");
}

export function getAgentExportUrl(sessionId: string): string {
  return `${API_BASE}/api/v1/agent/sessions/${sessionId}/export`;
}

export async function reproduceAgentSession(
  sessionId: string,
): Promise<ReproduceSessionResponse> {
  return requestJson<ReproduceSessionResponse>(
    `/api/v1/agent/sessions/${sessionId}/reproduce`,
    { method: "POST" },
  );
}
