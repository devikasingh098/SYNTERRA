import React, { useState } from "react";
import {
  CalendarClock,
  CheckCircle2,
  FlaskConical,
  Loader2,
  Play,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { EditorialDivider } from "../components/EditorialDivider";
import { StatusBadge } from "../components/StatusBadge";
import {
  ApiClientError,
  getApiHealth,
  getDateShiftVerification,
  getPrivacyReport,
  runCohortQuery,
  validateDatasetDirectory,
} from "../lib/api";
import type { DateShiftVerificationResponse } from "../lib/types";

interface ProbeResult {
  id: string;
  name: string;
  category: string;
  passed: boolean;
  detail: string;
  durationMs: number;
  executedAt: string;
}

const ADVERSARIAL_SCENARIOS = [
  {
    name: "Unsupported HbA1c Unit",
    input: "LOINC 4548-4 with UNITS = 'mg/dL'",
    expected: "Rejected (UNSUPPORTED_HBA1C_UNIT); original value quarantined without PII.",
  },
  {
    name: "Impossible Calendar Date",
    input: "2021-02-30, 1790-01-01, or STOP < START",
    expected: "Rejected with INVALID_*_DATE reason code and counted in rejection_audit.",
  },
  {
    name: "Unknown Patient Reference",
    input: "Condition or lab referencing unknown PATIENT",
    expected: "Rejected at referential_integrity (UNKNOWN_PATIENT_REFERENCE).",
  },
  {
    name: "Duplicate Records",
    input: "Exact duplicate observation or medication keys",
    expected: "Deterministically deduplicated; excess rows audited.",
  },
  {
    name: "Individual-Isolation Query",
    input: "include_patient_ids=true or patient_pseudonym filter",
    expected: "Blocked with HTTP 403 Forbidden.",
  },
  {
    name: "Small-Cell Disclosure Attempt",
    input: "Cohort bucket containing 1–9 patients",
    expected: "Masked as '<10 (suppressed)' with value=null.",
  },
];

export const ValidationPage: React.FC = () => {
  const [dateShift, setDateShift] = useState<DateShiftVerificationResponse | null>(null);
  const [checkingShift, setCheckingShift] = useState(false);
  const [badPathDemo, setBadPathDemo] = useState<string | null>(null);
  const [runningSuite, setRunningSuite] = useState(false);
  const [probeHistory, setProbeHistory] = useState<ProbeResult[]>([]);

  const handleDateShiftCheck = async () => {
    setCheckingShift(true);
    try {
      const res = await getDateShiftVerification();
      setDateShift(res);
    } finally {
      setCheckingShift(false);
    }
  };

  const handleTestBadDirectory = async () => {
    setBadPathDemo(null);
    try {
      await validateDatasetDirectory("C:\\nonexistent\\bad-clinical-folder");
    } catch (err) {
      setBadPathDemo(
        err instanceof Error
          ? `Rejected (HTTP 400): ${err.message}`
          : "Rejected invalid folder.",
      );
    }
  };

  const handleRunAllLiveProbes = async () => {
    setRunningSuite(true);
    const results: ProbeResult[] = [];
    const runProbe = async (
      id: string,
      name: string,
      category: string,
      fn: () => Promise<{ passed: boolean; detail: string }>,
    ) => {
      const started = performance.now();
      try {
        const outcome = await fn();
        results.push({
          id,
          name,
          category,
          passed: outcome.passed,
          detail: outcome.detail,
          durationMs: Math.round(performance.now() - started),
          executedAt: new Date().toLocaleTimeString(),
        });
      } catch (err) {
        results.push({
          id,
          name,
          category,
          passed: false,
          detail: err instanceof Error ? err.message : "Probe threw unexpected error",
          durationMs: Math.round(performance.now() - started),
          executedAt: new Date().toLocaleTimeString(),
        });
      }
    };

    await runProbe("P-01", "FastAPI & DuckDB Readiness", "Infrastructure", async () => {
      const h = await getApiHealth();
      return {
        passed: h.status === "healthy" && h.database.connected,
        detail: `HTTP 200 · DuckDB ${h.database.engine_version} · cell >= ${h.privacy.min_cell_size}`,
      };
    });

    await runProbe("P-02", "Pseudonym Format & Key Guard", "Privacy", async () => {
      const p = await getPrivacyReport();
      return {
        passed: p.secret_key_configured && p.pseudonym_format_valid,
        detail: `${p.standardized_patient_count.toLocaleString()} subjects · format ${p.pseudonym_format} verified`,
      };
    });

    await runProbe("P-03", "Date-Shift Invariance Check", "Correctness", async () => {
      const ds = await getDateShiftVerification();
      setDateShift(ds);
      return {
        passed: ds.invariant,
        detail: ds.has_data
          ? `Unshifted ${ds.unshifted_count.display} == Shifted ${ds.shifted_count.display}`
          : "Invariant (no dataset loaded)",
      };
    });

    await runProbe("P-04", "Adversarial Nonexistent Directory Guard", "Bad Input", async () => {
      try {
        await validateDatasetDirectory("C:\\nonexistent\\bad-clinical-folder");
        return { passed: false, detail: "Expected HTTP 400 rejection" };
      } catch (err) {
        const status = err instanceof ApiClientError ? err.statusCode : 0;
        const msg = err instanceof Error ? err.message : "Rejected";
        setBadPathDemo(`Rejected (HTTP ${status}): ${msg}`);
        return {
          passed: status === 400 || status === 403,
          detail:
            status === 403
              ? `Blocked with HTTP 403 (admin ingestion guard active)`
              : `Blocked with HTTP ${status} (${msg})`,
        };
      }
    });

    await runProbe("P-05", "Individual-Isolation Export Block", "Privacy", async () => {
      try {
        await runCohortQuery({ group_by: "gender", include_patient_ids: true, limit: 20 });
        return { passed: false, detail: "Expected HTTP 403 block" };
      } catch (err) {
        const status = err instanceof ApiClientError ? err.statusCode : 0;
        return {
          passed: status === 403,
          detail: `Blocked with HTTP ${status} (row-level export prohibited)`,
        };
      }
    });

    await runProbe("P-06", "Micro-Limit (limit < 10) Block", "Privacy", async () => {
      try {
        await runCohortQuery({ group_by: "gender", limit: 1 });
        return { passed: false, detail: "Expected HTTP 403 block" };
      } catch (err) {
        const status = err instanceof ApiClientError ? err.statusCode : 0;
        return {
          passed: status === 403,
          detail: `Blocked with HTTP ${status} (micro-limit rejected)`,
        };
      }
    });

    setProbeHistory(results);
    setRunningSuite(false);
  };

  const passedCount = probeHistory.filter((p) => p.passed).length;
  const failedCount = probeHistory.filter((p) => !p.passed).length;

  return (
    <div className="space-y-10">
      {/* Studio Testing Header */}
      <section className="studio-panel rounded-2xl p-6 sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <StatusBadge label="SCIENTIFIC TESTING STUDIO" variant="cobalt" mono />
            <h1 className="mt-3 text-3xl font-extrabold tracking-tight text-[#20231F] sm:text-4xl">
              Validation Lab
            </h1>
            <p className="mt-1.5 max-w-2xl text-sm text-[#5A5D55]">
              Execute live backend probes against DuckDB, adversarial bad-input guards, privacy isolation policies, and per-patient date-shift invariance.
            </p>
          </div>
          <button
            type="button"
            onClick={handleRunAllLiveProbes}
            disabled={runningSuite}
            className="studio-btn-primary inline-flex items-center gap-2 rounded-full px-5 py-3 text-xs font-bold uppercase tracking-wide disabled:opacity-50"
          >
            {runningSuite ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Play className="h-3.5 w-3.5" />
            )}
            {runningSuite ? "Executing Live Probes..." : "Run All Live Guard Probes"}
          </button>
        </div>

        {/* Live Suite Summary Strip */}
        <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="rounded-xl border-[1.5px] border-[#20231F] bg-[#F5F2EA] p-4">
            <p className="font-mono text-[10px] uppercase text-[#5A5D55]">Live Probes Run</p>
            <p className="mt-1 font-mono text-3xl font-bold text-[#20231F]">
              {probeHistory.length}
            </p>
          </div>
          <div className="rounded-xl border-[1.5px] border-[#20231F] bg-[#C7EF52] p-4">
            <p className="font-mono text-[10px] font-bold uppercase text-[#20231F]">Passed</p>
            <p className="mt-1 font-mono text-3xl font-extrabold text-[#20231F]">
              {passedCount}
            </p>
          </div>
          <div className="rounded-xl border-[1.5px] border-[#20231F] bg-[#FF784F]/25 p-4">
            <p className="font-mono text-[10px] font-bold uppercase text-[#20231F]">Failed</p>
            <p className="mt-1 font-mono text-3xl font-extrabold text-[#20231F]">
              {failedCount}
            </p>
          </div>
        </div>

        {probeHistory.length > 0 && (
          <div className="mt-6 space-y-2.5">
            {probeHistory.map((p) => (
              <div
                key={p.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border-[1.5px] border-[#20231F] bg-[#F5F2EA] px-4 py-3"
              >
                <div className="flex items-center gap-3">
                  {p.passed ? (
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-[#3457E8]" />
                  ) : (
                    <XCircle className="h-4 w-4 shrink-0 text-[#FF784F]" />
                  )}
                  <div>
                    <p className="text-xs font-extrabold text-[#20231F]">
                      <span className="mr-2 font-mono text-[#5A5D55]">{p.id}</span>
                      {p.name}
                    </p>
                    <p className="font-mono text-[11px] text-[#5A5D55]">{p.detail}</p>
                  </div>
                </div>
                <div className="flex items-center gap-2.5">
                  <span className="font-mono text-[11px] text-[#5A5D55]">
                    {p.durationMs}ms · {p.executedAt}
                  </span>
                  <StatusBadge
                    label={p.passed ? "PASSED" : "FAILED"}
                    variant={p.passed ? "lime" : "tangerine"}
                    mono
                  />
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* 01 // Date-Shift Invariance Bonus Verification */}
      <section className="space-y-5">
        <EditorialDivider
          index="01"
          title="Date-Shift Invariance Verification"
          subtitle="Constant per-patient offset across all 4 tables preserves research results"
        />

        <div className="studio-panel-dark rounded-2xl p-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-[#C7EF52] p-2.5 text-[#20231F]">
                <CalendarClock className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-base font-extrabold text-[#FFFFFF]">
                  Per-Patient Calendar Shift Equivalence Test
                </h3>
                <p className="text-xs text-[#E9E7DF]/75">
                  Verifies unshifted vs. shifted (0 to +364 day constant offset) cohort answer equality
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={handleDateShiftCheck}
              disabled={checkingShift}
              className="inline-flex items-center gap-2 rounded-full border-[1.5px] border-[#C7EF52] bg-[#C7EF52] px-4 py-2 text-xs font-bold text-[#20231F] disabled:opacity-50"
            >
              {checkingShift && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              Run Date-Shift Verification
            </button>
          </div>

          {dateShift && (
            <div className="mt-5 grid grid-cols-1 gap-4 rounded-xl border border-[#E9E7DF]/25 bg-[#FFFFFF]/5 p-4 sm:grid-cols-4">
              <div>
                <p className="font-mono text-[10px] uppercase text-[#E9E7DF]/70">Status</p>
                <div className="mt-1.5">
                  <StatusBadge
                    label={
                      !dateShift.has_data
                        ? "No Data Loaded"
                        : dateShift.invariant
                          ? "Invariant Passed"
                          : "Mismatch"
                    }
                    variant={
                      !dateShift.has_data
                        ? "stone"
                        : dateShift.invariant
                          ? "lime"
                          : "tangerine"
                    }
                    mono
                  />
                </div>
              </div>
              <div>
                <p className="font-mono text-[10px] uppercase text-[#E9E7DF]/70">Unshifted Result</p>
                <p className="mt-1 font-mono text-2xl font-bold text-[#FFFFFF]">
                  {dateShift.unshifted_count.display}
                </p>
              </div>
              <div>
                <p className="font-mono text-[10px] uppercase text-[#E9E7DF]/70">Shifted Result</p>
                <p className="mt-1 font-mono text-2xl font-bold text-[#C7EF52]">
                  {dateShift.shifted_count.display}
                </p>
              </div>
              <div>
                <p className="font-mono text-[10px] uppercase text-[#E9E7DF]/70">Subjects Checked</p>
                <p className="mt-1 font-mono text-2xl font-bold text-[#FFFFFF]">
                  {dateShift.patients_checked.toLocaleString()}
                </p>
              </div>
            </div>
          )}
        </div>
      </section>

      {/* 02 // Adversarial Bad-Input Guard Matrix */}
      <section className="space-y-5">
        <EditorialDivider
          index="02"
          title="Adversarial & Bad-Input Protection Matrix"
          subtitle="Automated Pytest suite + interactive endpoint verification"
          rightSlot={
            <button
              type="button"
              onClick={handleTestBadDirectory}
              className="studio-btn-secondary inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-bold"
            >
              <ShieldAlert className="h-3.5 w-3.5 text-[#FF784F]" />
              Test Bad Directory Guard
            </button>
          }
        />

        {badPathDemo && (
          <div className="rounded-xl border-[1.5px] border-[#20231F] bg-[#20231F] px-4 py-3 font-mono text-xs text-[#C7EF52]">
            {badPathDemo}
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {ADVERSARIAL_SCENARIOS.map((s, idx) => (
            <div key={s.name} className="studio-panel-flat rounded-2xl p-5">
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-2 text-sm font-extrabold text-[#20231F]">
                  <FlaskConical className="h-4 w-4 text-[#3457E8]" />
                  {s.name}
                </span>
                <span className="rounded bg-[#E9E7DF] px-2 py-0.5 font-mono text-[10px] font-bold text-[#20231F]">
                  CASE {String(idx + 1).padStart(2, "0")}
                </span>
              </div>
              <p className="mt-2 rounded-lg bg-[#F5F2EA] px-3 py-1.5 font-mono text-[11px] text-[#20231F]">
                {s.input}
              </p>
              <p className="mt-2 text-xs text-[#5A5D55]">{s.expected}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
