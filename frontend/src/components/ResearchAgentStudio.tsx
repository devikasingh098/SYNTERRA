import React, { useEffect, useState } from "react";
import {
  Bookmark,
  BookOpen,
  CheckCircle2,
  Download,
  GitCompare,
  Loader2,
  Play,
  Sparkles,
  Terminal,
} from "lucide-react";
import {
  askResearchAgent,
  compareAgentSessions,
  createAgentPlan,
  executeAgentPlan,
  getAgentConcepts,
  getAgentExportUrl,
  listAgentSessions,
  reproduceAgentSession,
  saveAgentSession,
} from "../lib/api";
import type {
  AgentExecutionResult,
  CompareSessionsResponse,
  ConceptCatalogResponse,
  ReproduceSessionResponse,
  ResearchQueryPlan,
  ResearchSessionRecord,
} from "../lib/types";
import { StatusBadge } from "./StatusBadge";

const SUGGESTED_QUESTIONS = [
  {
    label: "Official T2D + Metformin + HbA1c > 5.7%",
    question:
      "How many patients aged 18 or over when they started metformin, with type 2 diabetes, had at least one HbA1c above 5.7% after their first metformin date?",
  },
  {
    label: "IFCC Unit Conversion (53 mmol/mol)",
    question:
      "How many patients with type 2 diabetes started metformin and had HbA1c >= 53 mmol/mol after metformin?",
  },
  {
    label: "Hypertension + Lisinopril + SBP > 140",
    question:
      "How many patients with hypertension prescribed lisinopril had systolic blood pressure above 140 mm[Hg]?",
  },
  {
    label: "Prediabetes + BMI >= 30 (By Gender)",
    question:
      "How many patients with prediabetes had BMI >= 30 kg/m2 stratified by gender?",
  },
  {
    label: "Before vs After Metformin (HbA1c)",
    question:
      "Compare HbA1c before and after starting metformin among patients with type 2 diabetes.",
  },
  {
    label: "Missing Observation (No Creatinine)",
    question:
      "How many patients with type 2 diabetes have no recorded creatinine measurement?",
  },
  {
    label: "Ambiguous Test (Clarification)",
    question: "How many patients had high diabetes labs?",
  },
];

export const ResearchAgentStudio: React.FC = () => {
  const [question, setQuestion] = useState(SUGGESTED_QUESTIONS[0].question);
  const [parentSessionId, setParentSessionId] = useState<string | null>(null);
  const [planning, setPlanning] = useState(false);
  const [executing, setExecuting] = useState(false);
  const [activePlan, setActivePlan] = useState<ResearchQueryPlan | null>(null);
  const [execution, setExecution] = useState<AgentExecutionResult | null>(null);
  const [agentError, setAgentError] = useState<string | null>(null);

  const [sessions, setSessions] = useState<ResearchSessionRecord[]>([]);
  const [selectedCompareIds, setSelectedCompareIds] = useState<string[]>([]);
  const [comparison, setComparison] = useState<CompareSessionsResponse | null>(null);
  const [catalog, setCatalog] = useState<ConceptCatalogResponse | null>(null);
  const [showCatalog, setShowCatalog] = useState(false);
  const [reproResult, setReproResult] = useState<ReproduceSessionResponse | null>(null);
  const [reproducing, setReproducing] = useState(false);

  const refreshSessions = () => {
    listAgentSessions(15)
      .then(setSessions)
      .catch(() => {
        // Non-blocking session list refresh
      });
  };

  useEffect(() => {
    refreshSessions();
    getAgentConcepts()
      .then(setCatalog)
      .catch(() => {
        // Optional concept preview
      });
  }, []);

  const handlePlanOnly = async () => {
    if (!question.trim()) return;
    setPlanning(true);
    setAgentError(null);
    setExecution(null);
    setReproResult(null);
    try {
      const plan = await createAgentPlan(question, parentSessionId);
      setActivePlan(plan);
    } catch (err) {
      setAgentError(err instanceof Error ? err.message : "Failed to create query plan.");
    } finally {
      setPlanning(false);
    }
  };

  const handleExecuteActivePlan = async () => {
    if (!activePlan || activePlan.status !== "ready") return;
    setExecuting(true);
    setAgentError(null);
    setReproResult(null);
    try {
      const res = await executeAgentPlan(activePlan, { saveSession: false });
      setExecution(res);
      refreshSessions();
    } catch (err) {
      setAgentError(err instanceof Error ? err.message : "Query execution failed.");
    } finally {
      setExecuting(false);
    }
  };

  const handlePlanAndExecute = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    setPlanning(true);
    setExecuting(true);
    setAgentError(null);
    setReproResult(null);
    try {
      const res = await askResearchAgent(question, {
        parentSessionId,
        autoExecute: true,
        saveSession: false,
      });
      setActivePlan(res.plan);
      setExecution(res.execution);
      if (res.execution) {
        refreshSessions();
      }
    } catch (err) {
      setAgentError(err instanceof Error ? err.message : "Agent request blocked or failed.");
    } finally {
      setPlanning(false);
      setExecuting(false);
    }
  };

  const handleToggleSaveSession = async (session: ResearchSessionRecord) => {
    try {
      await saveAgentSession(session.session_id, !session.saved);
      refreshSessions();
    } catch {
      // ignore
    }
  };

  const handleToggleCompare = (sessionId: string) => {
    setSelectedCompareIds((prev) =>
      prev.includes(sessionId)
        ? prev.filter((id) => id !== sessionId)
        : prev.length < 4
          ? [...prev, sessionId]
          : prev,
    );
  };

  const handleCompareSelected = async () => {
    if (selectedCompareIds.length < 2) return;
    try {
      const res = await compareAgentSessions(selectedCompareIds);
      setComparison(res);
    } catch {
      // ignore
    }
  };

  const loadSessionIntoView = (session: ResearchSessionRecord) => {
    setQuestion(session.question_text);
    setActivePlan(session.plan);
    setExecution(session.execution);
    setParentSessionId(session.session_id);
    setReproResult(null);
    setAgentError(null);
  };

  const handleReproduceSession = async (sessionId: string) => {
    setReproducing(true);
    setReproResult(null);
    try {
      const res = await reproduceAgentSession(sessionId);
      setReproResult(res);
    } catch (err) {
      setAgentError(err instanceof Error ? err.message : "Failed to reproduce session.");
    } finally {
      setReproducing(false);
    }
  };

  const statusBadgeVariant = (status: ResearchQueryPlan["status"]) => {
    if (status === "ready") return "lime" as const;
    if (status === "needs_clarification") return "stone" as const;
    return "tangerine" as const;
  };

  return (
    <div className="space-y-8">
      {/* Research Question Composer + Suggested Prompts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="studio-panel rounded-2xl p-6 lg:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <StatusBadge label="CLINICAL RESEARCH AGENT" variant="cobalt" mono />
              {parentSessionId && (
                <button
                  type="button"
                  onClick={() => setParentSessionId(null)}
                  className="inline-flex items-center gap-1.5 rounded-full border border-[#20231F] bg-[#C7EF52] px-2.5 py-0.5 font-mono text-[10px] font-bold text-[#20231F]"
                >
                  Follow-up on {parentSessionId} ×
                </button>
              )}
            </div>
            <button
              type="button"
              onClick={() => setShowCatalog((v) => !v)}
              className="inline-flex items-center gap-1.5 font-mono text-xs font-semibold text-[#3457E8] hover:underline"
            >
              <BookOpen className="h-3.5 w-3.5" />
              {showCatalog ? "Hide Concept Catalog" : "Inspect Concept Mappings"}
            </button>
          </div>

          <form onSubmit={handlePlanAndExecute} className="mt-4 space-y-4">
            <div>
              <label
                htmlFor="agent-question-input"
                className="block font-mono text-[10px] font-semibold uppercase tracking-wider text-[#5A5D55]"
              >
                Natural-Language Clinical Research Question
              </label>
              <textarea
                id="agent-question-input"
                rows={3}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask a cohort question (e.g., How many adults with type 2 diabetes...) or a follow-up (e.g., Stratify them by gender)..."
                className="mt-1.5 w-full rounded-xl border-[1.5px] border-[#20231F] bg-[#F5F2EA] px-4 py-3 text-sm font-medium text-[#20231F] focus:bg-[#FFFFFF] focus:outline-none"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                onClick={handlePlanOnly}
                disabled={planning || executing || !question.trim()}
                className="studio-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-bold disabled:opacity-50"
              >
                {planning && !executing ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-[#3457E8]" />
                ) : (
                  <Sparkles className="h-3.5 w-3.5 text-[#3457E8]" />
                )}
                Preview Query Plan
              </button>

              <button
                type="submit"
                disabled={planning || executing || !question.trim()}
                className="studio-btn-primary inline-flex items-center gap-1.5 rounded-xl px-5 py-2.5 text-xs font-bold disabled:opacity-50"
              >
                {executing ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Play className="h-3.5 w-3.5" />
                )}
                Plan &amp; Execute Query
              </button>
            </div>
          </form>

          {/* Suggested Questions */}
          <div className="mt-5 border-t border-[#20231F]/15 pt-4">
            <p className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#5A5D55]">
              Suggested Research Queries
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              {SUGGESTED_QUESTIONS.map((item) => (
                <button
                  key={item.label}
                  type="button"
                  onClick={() => {
                    setQuestion(item.question);
                    setParentSessionId(null);
                  }}
                  className="rounded-full border border-[#20231F] bg-[#FFFFFF] px-3 py-1 text-[11px] font-semibold text-[#20231F] transition-colors hover:bg-[#C7EF52]"
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          {agentError && (
            <div
              role="alert"
              className="mt-4 rounded-xl border-[1.5px] border-[#20231F] bg-[#FF784F] px-4 py-3 text-xs font-semibold text-[#20231F]"
            >
              {agentError}
            </div>
          )}
        </div>

        {/* Previous Research Sessions & Multi-Cohort Comparison */}
        <div className="studio-panel-stone flex flex-col justify-between rounded-2xl p-6 lg:col-span-4">
          <div>
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-extrabold uppercase tracking-wide text-[#20231F]">
                Research Sessions
              </h3>
              <button
                type="button"
                onClick={handleCompareSelected}
                disabled={selectedCompareIds.length < 2}
                className="inline-flex items-center gap-1 rounded-full border border-[#20231F] bg-[#FFFFFF] px-2.5 py-1 font-mono text-[10px] font-bold text-[#20231F] disabled:opacity-40"
              >
                <GitCompare className="h-3 w-3 text-[#3457E8]" />
                Compare ({selectedCompareIds.length})
              </button>
            </div>
            <p className="mt-0.5 text-[11px] text-[#5A5D55]">
              Revisit queries, launch follow-ups, or select 2+ to compare
            </p>

            <div className="mt-4 max-h-64 space-y-2 overflow-y-auto pr-1">
              {sessions.length === 0 ? (
                <p className="rounded-xl border border-dashed border-[#20231F] bg-[#FFFFFF] p-4 text-xs text-[#5A5D55]">
                  Execute a research question to record an auditable session here.
                </p>
              ) : (
                sessions.map((s) => (
                  <div
                    key={s.session_id}
                    className="rounded-xl border border-[#20231F] bg-[#FFFFFF] p-3 text-xs"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <label className="flex cursor-pointer items-center gap-2">
                        <input
                          type="checkbox"
                          checked={selectedCompareIds.includes(s.session_id)}
                          onChange={() => handleToggleCompare(s.session_id)}
                          aria-label={`Select ${s.session_id} for comparison`}
                        />
                        <button
                          type="button"
                          onClick={() => loadSessionIntoView(s)}
                          className="text-left font-bold text-[#20231F] hover:text-[#3457E8]"
                        >
                          {s.title}
                        </button>
                      </label>
                      <button
                        type="button"
                        onClick={() => handleToggleSaveSession(s)}
                        title={s.saved ? "Saved" : "Save session"}
                        className={`rounded p-1 ${
                          s.saved ? "bg-[#C7EF52] text-[#20231F]" : "text-[#5A5D55] hover:bg-[#E9E7DF]"
                        }`}
                      >
                        <Bookmark className="h-3.5 w-3.5" />
                      </button>
                    </div>
                    <div className="mt-1.5 flex items-center justify-between font-mono text-[10px] text-[#5A5D55]">
                      <span>{s.session_id}</span>
                      <span className="font-bold text-[#3457E8]">
                        {s.execution ? `${s.execution.matching_patient_count.display} pts` : s.status}
                      </span>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          {comparison && (
            <div className="mt-4 rounded-xl border-[1.5px] border-[#20231F] bg-[#FFFFFF] p-3">
              <p className="font-mono text-[10px] font-bold uppercase text-[#3457E8]">
                Cohort Size Comparison
              </p>
              <div className="mt-2 space-y-1.5 text-xs">
                {comparison.items.map((item) => (
                  <div key={item.session_id} className="flex items-center justify-between gap-2">
                    <span className="truncate font-medium text-[#20231F]">{item.title}</span>
                    <span className="shrink-0 font-mono font-bold text-[#3457E8]">
                      {item.matching_patient_count.display}
                    </span>
                  </div>
                ))}
              </div>
              {comparison.differencing_warnings && comparison.differencing_warnings.length > 0 && (
                <div className="mt-2.5 space-y-1 rounded-lg border border-[#20231F] bg-[#FF784F]/20 px-2.5 py-2 text-[10px] font-semibold text-[#20231F]">
                  {comparison.differencing_warnings.map((w, idx) => (
                    <p key={idx}>{w}</p>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Auditable Concept Mapping Catalog (Collapsible) */}
      {showCatalog && catalog && (
        <div className="studio-panel rounded-2xl p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-base font-extrabold text-[#20231F]">
              Audited Dataset Concept Catalog
            </h3>
            <StatusBadge label="Dataset-Grounded Coverage" variant="lime" mono />
          </div>
          <p className="mt-1 text-xs text-[#5A5D55]">{catalog.coverage_disclaimer}</p>
          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-3">
            <div className="rounded-xl border border-[#20231F] bg-[#F5F2EA] p-4">
              <p className="font-mono text-[10px] font-bold uppercase text-[#3457E8]">
                Top SNOMED Conditions
              </p>
              <div className="mt-2 max-h-48 space-y-1 overflow-y-auto font-mono text-[11px]">
                {catalog.conditions.slice(0, 10).map((c) => (
                  <div key={c.snomed_code} className="flex justify-between gap-2">
                    <span className="truncate">{c.snomed_code} · {c.description}</span>
                    <span className="shrink-0 font-bold">{c.patient_count_display}</span>
                  </div>
                ))}
              </div>
            </div>
            <div className="rounded-xl border border-[#20231F] bg-[#F5F2EA] p-4">
              <p className="font-mono text-[10px] font-bold uppercase text-[#3457E8]">
                Normalized Generics
              </p>
              <div className="mt-2 max-h-48 space-y-1 overflow-y-auto font-mono text-[11px]">
                {catalog.medications.slice(0, 10).map((m) => (
                  <div key={m.generic_name} className="flex justify-between gap-2">
                    <span className="truncate">{m.generic_name}</span>
                    <span className="shrink-0 font-bold">{m.patient_count_display}</span>
                  </div>
                ))}
              </div>
            </div>
            <div className="rounded-xl border border-[#20231F] bg-[#F5F2EA] p-4">
              <p className="font-mono text-[10px] font-bold uppercase text-[#3457E8]">
                LOINC Labs &amp; Units
              </p>
              <div className="mt-2 max-h-48 space-y-1 overflow-y-auto font-mono text-[11px]">
                {catalog.observations.slice(0, 10).map((o) => (
                  <div key={o.loinc_code} className="flex justify-between gap-2">
                    <span className="truncate">{o.loinc_code} ({o.unit ?? "—"})</span>
                    <span className="shrink-0 font-bold">{o.patient_count_display}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Query Planning Visualization */}
      {activePlan && (
        <div className="studio-panel rounded-2xl p-6">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b-[1.5px] border-[#20231F] pb-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge
                  label={`PLAN ${activePlan.plan_id}`}
                  variant={statusBadgeVariant(activePlan.status)}
                  mono
                />
                <span className="font-mono text-xs font-bold text-[#3457E8]">
                  {activePlan.intent}
                </span>
                {activePlan.is_follow_up && (
                  <StatusBadge
                    label={`Follow-up (${activePlan.follow_up_summary ?? "refined"})`}
                    variant="cobalt"
                    mono
                  />
                )}
              </div>
              <p className="mt-1.5 text-xs text-[#5A5D55]">{activePlan.confidence_note}</p>
            </div>

            {activePlan.status === "ready" && !execution && (
              <button
                type="button"
                onClick={handleExecuteActivePlan}
                disabled={executing}
                className="studio-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold"
              >
                {executing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
                Approve &amp; Execute Plan
              </button>
            )}
          </div>

          {activePlan.status === "needs_clarification" && (
            <div className="mt-4 rounded-xl border-[1.5px] border-[#20231F] bg-[#E9E7DF] p-4">
              <p className="text-sm font-bold text-[#20231F]">
                {activePlan.clarification_prompt}
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                {activePlan.clarification_options.map((opt) => (
                  <button
                    key={opt}
                    type="button"
                    onClick={() => setQuestion(opt)}
                    className="rounded-full border border-[#20231F] bg-[#FFFFFF] px-3 py-1.5 text-xs font-semibold text-[#20231F] hover:bg-[#C7EF52]"
                  >
                    Use: &ldquo;{opt}&rdquo;
                  </button>
                ))}
              </div>
            </div>
          )}

          {(activePlan.status === "unsupported" ||
            activePlan.status === "rejected_privacy" ||
            activePlan.status === "rejected_security") && (
            <div className="mt-4 rounded-xl border-[1.5px] border-[#20231F] bg-[#FF784F] p-4 text-xs font-semibold text-[#20231F]">
              {activePlan.rejection_or_unsupported_reason}
            </div>
          )}

          {activePlan.extracted_concepts.length > 0 && (
            <div className="mt-4">
              <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5A5D55]">
                Extracted Clinical Concepts &amp; Mappings
              </p>
              <div className="mt-2 flex flex-wrap gap-2">
                {activePlan.extracted_concepts.map((c, idx) => (
                  <span
                    key={`${c.code}-${idx}`}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[#20231F] bg-[#F5F2EA] px-3 py-1.5 font-mono text-[11px] text-[#20231F]"
                  >
                    <span className="font-bold text-[#3457E8]">{c.code_system} {c.code}</span>
                    <span>→ {c.canonical_label}</span>
                    {c.notes && <span className="text-[#5A5D55]">({c.notes})</span>}
                  </span>
                ))}
              </div>
            </div>
          )}

          {activePlan.sql_preview && (
            <div className="mt-4 rounded-xl border border-[#20231F] bg-[#20231F] p-4 font-mono text-[11px] text-[#C7EF52]">
              <div className="mb-1.5 flex items-center gap-1.5 text-[10px] uppercase text-[#E9E7DF]/70">
                <Terminal className="h-3.5 w-3.5" />
                Validated DuckDB Query Plan Preview
              </div>
              <pre className="overflow-x-auto whitespace-pre-wrap leading-relaxed text-[#F5F2EA]">
                {activePlan.sql_preview}
              </pre>
            </div>
          )}
        </div>
      )}

      {/* Execution Result: Aggregate Output, Funnel, Methodology & Permitted Export */}
      {execution && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="studio-panel-dark rounded-2xl p-6 lg:col-span-5">
            <div className="flex items-center justify-between gap-2">
              <StatusBadge label="VERIFIED RESULT" variant="lime" mono />
              <span className="font-mono text-[11px] text-[#E9E7DF]/70">
                {execution.execution_ms} ms · {execution.dataset_fingerprint}
              </span>
            </div>

            <p className="mt-5 font-mono text-[11px] uppercase tracking-wider text-[#E9E7DF]/70">
              Matching Cohort Patients
            </p>
            <p className="mt-1 font-mono text-6xl font-extrabold text-[#C7EF52]">
              {execution.matching_patient_count.value !== null
                ? execution.matching_patient_count.value.toLocaleString()
                : execution.matching_patient_count.display}
            </p>
            <p className="mt-2 text-xs leading-relaxed text-[#E9E7DF]/85">
              {execution.explanation.result_interpretation}
            </p>

            {execution.differencing_guard_note && (
              <div className="mt-3 rounded-xl border border-[#FF784F] bg-[#FF784F]/20 px-3 py-2 text-[11px] text-[#FF784F]">
                {execution.differencing_guard_note}
              </div>
            )}

            <div className="mt-5 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => setParentSessionId(execution.session_id)}
                className="rounded-full border border-[#C7EF52] bg-[#C7EF52] px-3.5 py-1.5 text-xs font-bold text-[#20231F]"
              >
                Ask Follow-up on Result
              </button>
              <button
                type="button"
                onClick={() => handleReproduceSession(execution.session_id)}
                disabled={reproducing}
                className="rounded-full border border-[#E9E7DF]/40 bg-[#FFFFFF]/10 px-3.5 py-1.5 text-xs font-bold text-[#FFFFFF] hover:bg-[#FFFFFF]/20 disabled:opacity-50"
              >
                {reproducing ? "Reproducing..." : "Verify Reproducibility"}
              </button>
              <a
                href={getAgentExportUrl(execution.session_id)}
                className="inline-flex items-center gap-1.5 rounded-full border border-[#E9E7DF]/40 bg-[#FFFFFF]/10 px-3.5 py-1.5 text-xs font-bold text-[#FFFFFF] hover:bg-[#FFFFFF]/20"
              >
                <Download className="h-3.5 w-3.5" />
                Export Aggregate CSV
              </a>
            </div>

            {reproResult && (
              <div className="mt-3 rounded-xl border border-[#C7EF52]/50 bg-[#FFFFFF]/10 p-3 font-mono text-[11px] text-[#C7EF52]">
                Reproduced: {reproResult.reproduced_count_display} · Fingerprint match:{" "}
                {String(reproResult.fingerprint_matched)} · Count match:{" "}
                {String(reproResult.counts_matched)}
              </div>
            )}

            {execution.before_after_comparison && (
              <div className="mt-5 space-y-2 border-t border-[#E9E7DF]/20 pt-4 font-mono text-xs">
                <p className="text-[10px] uppercase text-[#C7EF52]">
                  Pre vs Post {execution.before_after_comparison.index_medication} ({execution.before_after_comparison.lab_label}) · patient-level mean
                </p>
                <div className="space-y-1 rounded-lg bg-[#FFFFFF]/10 px-3 py-2">
                  <div className="flex justify-between">
                    <span>Pre-treatment</span>
                    <span>
                      {execution.before_after_comparison.patients_with_pre_observation.display} pts · {execution.before_after_comparison.pre_mean_value ?? "—"} {execution.before_after_comparison.unit}
                    </span>
                  </div>
                  <p className="text-[10px] text-[#E9E7DF]/65">
                    {execution.before_after_comparison.pre_observation_count.toLocaleString()} obs · obs-level mean {execution.before_after_comparison.pre_obs_level_mean ?? "—"} {execution.before_after_comparison.unit}
                  </p>
                </div>
                <div className="space-y-1 rounded-lg bg-[#FFFFFF]/10 px-3 py-2">
                  <div className="flex justify-between">
                    <span>Post-treatment</span>
                    <span>
                      {execution.before_after_comparison.patients_with_post_observation.display} pts · {execution.before_after_comparison.post_mean_value ?? "—"} {execution.before_after_comparison.unit}
                    </span>
                  </div>
                  <p className="text-[10px] text-[#E9E7DF]/65">
                    {execution.before_after_comparison.post_observation_count.toLocaleString()} obs · obs-level mean {execution.before_after_comparison.post_obs_level_mean ?? "—"} {execution.before_after_comparison.unit}
                  </p>
                </div>
                <div className="flex justify-between rounded-lg bg-[#FFFFFF]/5 px-3 py-1.5 text-[10px] text-[#E9E7DF]/80">
                  <span>Paired (both periods)</span>
                  <span>{execution.before_after_comparison.patients_with_both_periods.display}</span>
                </div>
                {execution.before_after_comparison.comparability_warning && (
                  <div className="rounded-lg border border-[#FF784F] bg-[#FF784F]/20 px-3 py-2 font-sans text-[11px] leading-snug text-[#FF784F]">
                    {execution.before_after_comparison.comparability_warning}
                  </div>
                )}
              </div>
            )}

            {execution.stratified_results.length > 0 && (
              <div className="mt-5 space-y-2 border-t border-[#E9E7DF]/20 pt-4">
                <p className="font-mono text-[10px] uppercase text-[#C7EF52]">
                  Stratified Breakdown (Suppressed &lt; {execution.min_cell_size})
                </p>
                {execution.stratified_results.map((r) => (
                  <div
                    key={r.label}
                    className="flex items-center justify-between rounded-lg bg-[#FFFFFF]/10 px-3 py-2 text-xs"
                  >
                    <span>{r.label}</span>
                    <span className="font-mono font-bold text-[#C7EF52]">
                      {r.patient_count.display}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="studio-panel space-y-5 rounded-2xl p-6 lg:col-span-7">
            <div>
              <h3 className="text-base font-extrabold text-[#20231F]">
                Aggregate Inclusion &amp; Exclusion Funnel
              </h3>
              <div className="mt-3 space-y-2">
                {execution.exclusion_funnel.map((step) => (
                  <div
                    key={step.step_number}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#20231F] bg-[#F5F2EA] px-4 py-2.5 text-xs"
                  >
                    <div>
                      <p className="font-bold text-[#20231F]">
                        {String(step.step_number).padStart(2, "0")} · {step.label}
                      </p>
                      <p className="font-mono text-[10px] text-[#5A5D55]">
                        {step.criterion_detail}
                      </p>
                    </div>
                    <div className="flex items-center gap-3 font-mono">
                      <span className="font-bold text-[#3457E8]">
                        {step.included_patients.display} in
                      </span>
                      {step.step_number > 0 && (
                        <span className="text-[#FF784F]">
                          -{step.excluded_from_prior.display} excl
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="border-t border-[#20231F]/15 pt-4 text-xs">
              <h3 className="flex items-center gap-1.5 text-sm font-extrabold text-[#20231F]">
                <CheckCircle2 className="h-4 w-4 text-[#3457E8]" />
                Explainable Methodology &amp; Limitations
              </h3>
              <div className="mt-2.5 space-y-2 text-[#5A5D55]">
                <p>
                  <strong className="text-[#20231F]">Date Rules:</strong>{" "}
                  {execution.explanation.date_rules_used.join(" ")}
                </p>
                <p>
                  <strong className="text-[#20231F]">Missing / Invalid Handling:</strong>{" "}
                  {execution.explanation.missing_and_invalid_handling}
                </p>
                <p>
                  <strong className="text-[#20231F]">Limitations:</strong>{" "}
                  {execution.explanation.limitations.join(" · ")}
                </p>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
