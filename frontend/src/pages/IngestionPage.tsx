import React, { useState } from "react";
import {
  CheckCircle2,
  FolderInput,
  Loader2,
  Play,
  Terminal,
} from "lucide-react";
import { EditorialDivider } from "../components/EditorialDivider";
import { StatusBadge } from "../components/StatusBadge";
import { runIngestionPipeline, validateDatasetDirectory } from "../lib/api";
import type {
  DirectoryValidationResponse,
  PipelineRunResponse,
  QualityReportResponse,
  SystemOverviewResponse,
} from "../lib/types";

interface IngestionPageProps {
  overview: SystemOverviewResponse | null;
  quality: QualityReportResponse | null;
  onIngestionComplete: () => void;
}

const PIPELINE_STAGES = [
  { step: "01", title: "Preflight & Headers", desc: "Verify 4 CSV files & columns" },
  { step: "02", title: "DuckDB Streaming", desc: "Vectorized C++ read_csv" },
  { step: "03", title: "Normalize & Link", desc: "Dates, RxNorm, HbA1c, FK" },
  { step: "04", title: "Pseudonymize", desc: "HMAC-SHA256 & PII strip" },
  { step: "05", title: "Audit Commit", desc: "Standardized + quarantine" },
];

export const IngestionPage: React.FC<IngestionPageProps> = ({
  overview,
  quality,
  onIngestionComplete,
}) => {
  const [inputDir, setInputDir] = useState("C:\\Users\\Hp\\synterra-data");
  const [validating, setValidating] = useState(false);
  const [ingesting, setIngesting] = useState(false);
  const [validationResult, setValidationResult] =
    useState<DirectoryValidationResponse | null>(null);
  const [runResult, setRunResult] = useState<PipelineRunResponse | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const datasets = overview?.datasets ?? [];
  const fileMetricMap = new Map(
    (quality?.file_metrics ?? []).map((m) => [m.dataset_name, m]),
  );
  const rejections = quality?.rejection_breakdown ?? [];

  const handleValidate = async () => {
    setValidating(true);
    setActionError(null);
    try {
      const res = await validateDatasetDirectory(inputDir);
      setValidationResult(res);
    } catch (err) {
      setValidationResult(null);
      setActionError(
        err instanceof Error ? err.message : "Directory validation failed.",
      );
    } finally {
      setValidating(false);
    }
  };

  const handleIngest = async () => {
    setIngesting(true);
    setActionError(null);
    try {
      const res = await runIngestionPipeline(inputDir);
      setRunResult(res);
      onIngestionComplete();
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Pipeline execution failed.",
      );
    } finally {
      setIngesting(false);
    }
  };

  return (
    <div className="space-y-10">
      {/* Studio Command Header */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="studio-panel rounded-2xl p-6 sm:p-8 lg:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <StatusBadge label="STREAMING CSV ENGINE" variant="cobalt" mono />
            <StatusBadge
              label={overview?.has_ingested_data ? "Dataset Loaded" : "Ready to Ingest"}
              variant={overview?.has_ingested_data ? "lime" : "stone"}
              mono
            />
          </div>

          <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-[#20231F] sm:text-4xl">
            Data Ingestion Studio
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-[#5A5D55]">
            Point the pipeline to any server-side folder containing the four synthetic clinical CSVs. DuckDB streams and normalizes records in-process so multi-million-row tables never enter browser memory.
          </p>

          <div className="mt-6 flex flex-col gap-3 sm:flex-row">
            <div className="relative flex-1">
              <FolderInput className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#5A5D55]" />
              <input
                type="text"
                value={inputDir}
                onChange={(e) => setInputDir(e.target.value)}
                placeholder="Enter dataset folder path..."
                aria-label="Dataset folder path"
                className="w-full rounded-xl border-[1.5px] border-[#20231F] bg-[#F5F2EA] py-3 pl-10 pr-4 font-mono text-xs text-[#20231F] focus:bg-[#FFFFFF] focus:outline-none"
              />
            </div>
            <div className="flex flex-wrap gap-2.5">
              <button
                type="button"
                onClick={handleValidate}
                disabled={validating || ingesting || !inputDir.trim()}
                className="studio-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-4 py-3 text-xs font-bold disabled:opacity-50"
              >
                {validating ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-[#3457E8]" />
                ) : (
                  <CheckCircle2 className="h-3.5 w-3.5 text-[#3457E8]" />
                )}
                Validate Folder
              </button>
              <button
                type="button"
                onClick={handleIngest}
                disabled={ingesting || validating || !inputDir.trim()}
                className="studio-btn-primary inline-flex items-center gap-1.5 rounded-xl px-5 py-3 text-xs font-bold disabled:opacity-50"
              >
                {ingesting ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Play className="h-3.5 w-3.5" />
                )}
                {ingesting ? "Streaming via DuckDB..." : "Run Ingestion Pipeline"}
              </button>
            </div>
          </div>

          {actionError && (
            <div
              role="alert"
              className="mt-4 rounded-xl border-[1.5px] border-[#20231F] bg-[#FF784F] px-4 py-3 text-xs font-semibold text-[#20231F]"
            >
              {actionError}
            </div>
          )}

          {validationResult && (
            <div className="mt-5 rounded-xl border-[1.5px] border-[#20231F] bg-[#C7EF52]/35 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-extrabold uppercase tracking-wide text-[#20231F]">
                  Preflight Validated ({validationResult.files.length} Files)
                </span>
                <span className="font-mono text-[11px] text-[#20231F]">
                  {validationResult.input_dir}
                </span>
              </div>
              <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                {validationResult.files.map((f) => (
                  <div
                    key={f.filename}
                    className="rounded-lg border border-[#20231F] bg-[#FFFFFF] p-3"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-xs font-bold text-[#3457E8]">
                        {f.filename}
                      </span>
                      <span className="font-mono text-[11px] text-[#5A5D55]">
                        {(f.size_bytes / (1024 * 1024)).toFixed(2)} MB
                      </span>
                    </div>
                    <p className="mt-1 font-mono text-[11px] text-[#5A5D55]">
                      {f.columns.length} columns: {f.columns.slice(0, 5).join(", ")}
                      {f.columns.length > 5 ? ` +${f.columns.length - 5}` : ""}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {runResult && (
            <div className="mt-5 rounded-xl border-[1.5px] border-[#20231F] bg-[#20231F] p-4 text-[#F5F2EA]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono text-xs font-bold text-[#C7EF52]">
                  COMPLETED · {runResult.run_id}
                </span>
                <span className="font-mono text-xs">
                  {runResult.duration_seconds}s
                </span>
              </div>
              <p className="mt-1.5 font-mono text-xs text-[#E9E7DF]">
                Read {runResult.total_rows_read.toLocaleString()} · Accepted{" "}
                {runResult.total_rows_accepted.toLocaleString()} · Rejected{" "}
                {runResult.total_rows_rejected.toLocaleString()}
              </p>
            </div>
          )}
        </div>

        {/* Right: 5-Stage Processing Flow */}
        <div className="studio-panel-dark flex flex-col justify-between rounded-2xl p-6 lg:col-span-4">
          <div>
            <div className="flex items-center justify-between">
              <span className="font-mono text-[11px] font-semibold uppercase tracking-[0.08em] text-[#C7EF52]">
                Pipeline Architecture
              </span>
              <Terminal className="h-4 w-4 text-[#C7EF52]" />
            </div>
            <div className="mt-4 space-y-2.5">
              {PIPELINE_STAGES.map((s) => {
                const active = ingesting || Boolean(overview?.has_ingested_data);
                return (
                  <div
                    key={s.step}
                    className="flex items-center gap-3 rounded-xl border border-[#E9E7DF]/20 bg-[#FFFFFF]/5 px-3.5 py-2.5"
                  >
                    <span
                      className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                        active
                          ? "bg-[#C7EF52] text-[#20231F]"
                          : "bg-[#E9E7DF]/20 text-[#E9E7DF]"
                      }`}
                    >
                      {s.step}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-bold text-[#FFFFFF]">{s.title}</p>
                      <p className="truncate text-[11px] text-[#E9E7DF]/70">{s.desc}</p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="mt-5 rounded-xl border border-[#E9E7DF]/25 bg-[#FFFFFF]/5 p-3 font-mono text-[11px] text-[#E9E7DF]">
            python -m app.pipeline.run --input-dir &quot;...&quot;
          </div>
        </div>
      </section>

      {/* 02 // Four Source Datasets Visual Matrix */}
      <section className="space-y-5">
        <EditorialDivider
          index="01"
          title="Four Source Datasets & Processing Accounting"
          subtitle="Accepted vs. quarantined row ratios per CSV contract"
        />

        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          {datasets.map((slot) => {
            const m = fileMetricMap.get(slot.dataset_name);
            const loaded = m?.rows_loaded ?? slot.row_count;
            const accepted = m?.rows_accepted ?? slot.row_count;
            const rejected = m?.rows_rejected ?? 0;
            const acceptPct = loaded > 0 ? (accepted / loaded) * 100 : 0;

            return (
              <div key={slot.dataset_name} className="studio-panel rounded-2xl p-6">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-base font-bold text-[#3457E8]">
                    {slot.expected_filename}
                  </span>
                  <StatusBadge
                    label={loaded > 0 ? `${accepted.toLocaleString()} accepted` : "Awaiting Ingestion"}
                    variant={loaded > 0 ? "lime" : "stone"}
                    mono
                  />
                </div>
                <p className="mt-1.5 text-xs text-[#5A5D55]">{slot.description}</p>

                {/* Visual Accepted vs Rejected Proportional Bar */}
                <div className="mt-4">
                  <div className="flex justify-between font-mono text-[11px] text-[#5A5D55]">
                    <span>Loaded: {loaded.toLocaleString()}</span>
                    <span>Rejected: {rejected.toLocaleString()}</span>
                  </div>
                  <div className="mt-1.5 flex h-3 w-full overflow-hidden rounded-full border border-[#20231F] bg-[#E9E7DF]">
                    <div
                      className="h-full bg-[#3457E8]"
                      style={{ width: `${acceptPct}%` }}
                    />
                    {rejected > 0 && (
                      <div
                        className="h-full bg-[#FF784F]"
                        style={{ width: `${Math.max(2, 100 - acceptPct)}%` }}
                      />
                    )}
                  </div>
                </div>

                <div className="mt-4 flex flex-wrap gap-1.5">
                  {slot.required_columns.map((col) => (
                    <span
                      key={col}
                      className="rounded border border-[#20231F] bg-[#F5F2EA] px-2 py-0.5 font-mono text-[11px] font-medium text-[#20231F]"
                    >
                      {col}
                    </span>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* 03 // Rejection Breakdown & Ingestion History */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="studio-panel-stone rounded-2xl p-6 lg:col-span-5">
          <h3 className="text-base font-extrabold text-[#20231F]">
            Rejection Reason Breakdown
          </h3>
          <p className="mt-0.5 text-xs text-[#5A5D55]">
            Quarantined rows from the active ingestion run
          </p>
          <div className="mt-4 space-y-2.5">
            {rejections.length === 0 ? (
              <p className="rounded-xl border border-dashed border-[#20231F] bg-[#FFFFFF] p-4 text-xs text-[#5A5D55]">
                No rejected rows recorded yet.
              </p>
            ) : (
              rejections.map((r, i) => (
                <div
                  key={`${r.source_file}-${r.reason_code}-${i}`}
                  className="flex items-center justify-between rounded-xl border-[1.5px] border-[#20231F] bg-[#FFFFFF] px-4 py-3"
                >
                  <div>
                    <p className="font-mono text-xs font-bold text-[#20231F]">
                      {r.reason_code}
                    </p>
                    <p className="font-mono text-[11px] text-[#5A5D55]">
                      {r.source_file} · {r.processing_stage}
                    </p>
                  </div>
                  <StatusBadge
                    label={r.rejected_count.toLocaleString()}
                    variant="tangerine"
                    mono
                    dot={false}
                  />
                </div>
              ))
            )}
          </div>
        </div>

        <div className="studio-panel rounded-2xl p-6 lg:col-span-7">
          <h3 className="text-base font-extrabold text-[#20231F]">
            Ingestion Run History
          </h3>
          <p className="mt-0.5 text-xs text-[#5A5D55]">
            Reproducible execution snapshots stored in DuckDB
          </p>
          <div className="mt-4 space-y-2.5">
            {(overview?.recent_runs ?? []).length === 0 ? (
              <p className="rounded-xl border border-dashed border-[#20231F] bg-[#F5F2EA] p-4 text-xs text-[#5A5D55]">
                No ingestion runs executed yet.
              </p>
            ) : (
              overview!.recent_runs.map((run) => (
                <div
                  key={run.run_id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border-[1.5px] border-[#20231F] bg-[#F5F2EA] px-4 py-3 font-mono text-xs"
                >
                  <div>
                    <span className="font-bold text-[#3457E8]">{run.run_id}</span>
                    <span className="ml-2 text-[#5A5D55]">({run.source_label})</span>
                  </div>
                  <div className="flex items-center gap-4">
                    <span>read: {run.total_rows_read.toLocaleString()}</span>
                    <span className="font-bold text-[#20231F]">
                      accepted: {run.total_rows_accepted.toLocaleString()}
                    </span>
                    <StatusBadge
                      label={`${run.total_rows_rejected.toLocaleString()} rej`}
                      variant={run.total_rows_rejected > 0 ? "tangerine" : "lime"}
                      mono
                      dot={false}
                    />
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </section>
    </div>
  );
};
