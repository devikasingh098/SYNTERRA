import React from "react";
import { ArrowRight, Database, FileSpreadsheet, Lock, ShieldCheck } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { EditorialDivider } from "../components/EditorialDivider";
import { EmptyStatePanel } from "../components/EmptyStatePanel";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { StatusBadge } from "../components/StatusBadge";
import type {
  HealthResponse,
  NavigationRoute,
  PrivacyReportResponse,
  QualityReportResponse,
  ResearchSummaryResponse,
  SystemOverviewResponse,
} from "../lib/types";

interface OverviewPageProps {
  health: HealthResponse | null;
  overview: SystemOverviewResponse | null;
  quality: QualityReportResponse | null;
  privacy: PrivacyReportResponse | null;
  research: ResearchSummaryResponse | null;
  loading: boolean;
  onNavigate: (route: NavigationRoute) => void;
}

const CHART_COLORS = ["#3457E8", "#20231F", "#FF784F", "#3457E8"];

export const OverviewPage: React.FC<OverviewPageProps> = ({
  health,
  overview,
  quality,
  privacy,
  research,
  loading,
  onNavigate,
}) => {
  if (loading && !overview) {
    return <LoadingSkeleton />;
  }

  const datasets = overview?.datasets ?? [];
  const chartData = datasets.map((item) => ({
    dataset: item.dataset_name,
    records: item.row_count,
  }));

  const rq = research?.research_question;
  const totalRead = quality?.has_run ? quality.total_rows_read : 0;
  const totalAccepted = overview?.total_standardized_records ?? 0;
  const totalRejected = overview?.total_rejected_records ?? 0;
  const acceptanceRate =
    totalRead > 0 ? ((totalAccepted / totalRead) * 100).toFixed(2) : null;

  return (
    <div className="space-y-10">
      {/* 01 // Asymmetric Hero: Editorial Research Statement + Cobalt Finding Centerpiece */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Editorial Statement */}
        <div className="studio-panel flex flex-col justify-between rounded-2xl p-6 sm:p-8 lg:col-span-7">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge label="DUMROO HACKATHON · PROBLEM 3" variant="lime" mono dot={false} />
              <StatusBadge
                label={overview?.has_ingested_data ? "DATASET LIVE" : "AWAITING INGESTION"}
                variant={overview?.has_ingested_data ? "stone" : "tangerine"}
                mono
              />
            </div>

            <h1 className="mt-5 text-4xl font-extrabold leading-[0.98] tracking-[-0.035em] text-[#20231F] sm:text-5xl xl:text-[54px]">
              Clinical data.{" "}
              <span className="inline-block rounded-lg bg-[#C7EF52] px-2 py-0.5 text-[#20231F]">
                Connected
              </span>{" "}
              with precision.
            </h1>

            <p className="mt-4 max-w-xl text-sm leading-relaxed text-[#5A5D55] sm:text-base">
              SYNTERRA streams fragmented clinical CSV records into DuckDB, verifies referential linkage, enforces calendar-date and laboratory normalization, strips direct identifiers, and computes privacy-guarded cohort intelligence.
            </p>

            <div className="mt-6 flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => onNavigate("query")}
                className="studio-btn-primary inline-flex items-center gap-2 rounded-full px-5 py-2.5 text-xs font-bold uppercase tracking-wide"
              >
                Open Research Workspace
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => onNavigate("ingestion")}
                className="studio-btn-secondary inline-flex items-center gap-2 rounded-full px-5 py-2.5 text-xs font-bold uppercase tracking-wide"
              >
                Inspect Data Pipeline
              </button>
            </div>
          </div>

          {/* Oversized Live Pipeline Metrics Strip */}
          <div className="mt-8 grid grid-cols-1 gap-3 border-t-[1.5px] border-[#20231F] pt-6 sm:grid-cols-3">
            <div className="rounded-xl border-[1.5px] border-[#20231F] bg-[#F5F2EA] p-4">
              <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-[#5A5D55]">
                Standardized Records
              </p>
              <p className="mt-1.5 font-mono text-2xl font-bold tracking-tight text-[#20231F]">
                {totalAccepted.toLocaleString()}
              </p>
              <p className="mt-1 font-mono text-[11px] text-[#3457E8]">
                {acceptanceRate ? `${acceptanceRate}% retention` : "0% baseline"}
              </p>
            </div>

            <div className="rounded-xl border-[1.5px] border-[#20231F] bg-[#F5F2EA] p-4">
              <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-[#5A5D55]">
                Pseudonymized Subjects
              </p>
              <p className="mt-1.5 font-mono text-2xl font-bold tracking-tight text-[#20231F]">
                {(privacy?.standardized_patient_count ?? 0).toLocaleString()}
              </p>
              <p className="mt-1 font-mono text-[11px] text-[#5A5D55]">
                SYN-* HMAC-SHA256
              </p>
            </div>

            <div className="rounded-xl border-[1.5px] border-[#20231F] bg-[#FF784F]/20 p-4">
              <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-[#20231F]">
                Audited Rejections
              </p>
              <p className="mt-1.5 font-mono text-2xl font-bold tracking-tight text-[#20231F]">
                {totalRejected.toLocaleString()}
              </p>
              <p className="mt-1 font-mono text-[11px] text-[#20231F]">
                0 silent drops
              </p>
            </div>
          </div>
        </div>

        {/* Right: Featured Research Finding Centerpiece */}
        <div className="studio-panel-cobalt flex flex-col justify-between rounded-2xl p-6 sm:p-8 lg:col-span-5">
          <div>
            <div className="flex items-center justify-between gap-2">
              <span className="rounded-full border border-[#FFFFFF]/40 bg-[#20231F] px-3 py-1 font-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-[#C7EF52]">
                Featured Cohort Answer
              </span>
              <span className="font-mono text-[11px] text-[#FFFFFF]/80">
                LOINC 4548-4 · SNOMED 44054006
              </span>
            </div>

            <p className="mt-4 text-sm font-medium leading-relaxed text-[#FFFFFF]/90">
              {rq?.question ??
                "How many patients aged 18 or over when they started metformin, with type 2 diabetes (SNOMED 44054006), had at least one HbA1c above 5.7% after their first metformin date?"}
            </p>
          </div>

          <div className="my-6 rounded-2xl border-[1.5px] border-[#20231F] bg-[#20231F] p-5">
            <div className="flex items-baseline justify-between gap-3">
              <span className="font-mono text-[11px] uppercase tracking-[0.08em] text-[#E9E7DF]/75">
                Qualifying Patients
              </span>
              <StatusBadge
                label={research?.has_data ? "Computed in DuckDB" : "Awaiting Data"}
                variant={research?.has_data ? "lime" : "stone"}
                mono
              />
            </div>
            <p className="mt-2 font-mono text-6xl font-bold tracking-tight text-[#C7EF52]">
              {research?.has_data && rq
                ? rq.elevated_hba1c_after_metformin_patients.value !== null
                  ? rq.elevated_hba1c_after_metformin_patients.value.toLocaleString()
                  : rq.elevated_hba1c_after_metformin_patients.display
                : "0"}
            </p>
            <p className="mt-2 font-mono text-[11px] text-[#E9E7DF]/75">
              Calendar-date strict inequality: observation_date &gt; first_metformin_date
            </p>
          </div>

          {/* 3-Stage Cohort Funnel */}
          <div className="space-y-2">
            <div className="flex items-center justify-between rounded-xl border border-[#FFFFFF]/25 bg-[#FFFFFF]/10 px-4 py-2.5 text-xs">
              <span className="font-medium text-[#FFFFFF]">01 · Type 2 Diabetes (44054006)</span>
              <span className="font-mono font-bold text-[#C7EF52]">
                {rq ? rq.t2d_patients.display : "0"}
              </span>
            </div>
            <div className="flex items-center justify-between rounded-xl border border-[#FFFFFF]/25 bg-[#FFFFFF]/10 px-4 py-2.5 text-xs">
              <span className="font-medium text-[#FFFFFF]">02 · Adults (&ge;18y) Starting Metformin</span>
              <span className="font-mono font-bold text-[#C7EF52]">
                {rq ? rq.adult_t2d_metformin_patients.display : "0"}
              </span>
            </div>
            <div className="flex items-center justify-between rounded-xl border border-[#20231F] bg-[#C7EF52] px-4 py-2.5 text-xs text-[#20231F]">
              <span className="font-bold">03 · Follow-up HbA1c &gt; 5.7%</span>
              <span className="font-mono font-extrabold">
                {rq ? rq.elevated_hba1c_after_metformin_patients.display : "0"}
              </span>
            </div>
          </div>
        </div>
      </section>

      {/* 02 // Dataset Health & Privacy Posture */}
      <section className="space-y-5">
        <EditorialDivider
          index="01"
          title="Dataset Health & Privacy Posture"
          subtitle="Live DuckDB analytical tables paired with runtime de-identification guards"
        />

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Dark Graphite Privacy Block */}
          <div className="studio-panel-dark flex flex-col justify-between rounded-2xl p-6 lg:col-span-5">
            <div>
              <div className="flex items-center justify-between">
                <span className="font-mono text-[11px] font-semibold uppercase tracking-[0.08em] text-[#C7EF52]">
                  Governance Vault
                </span>
                <Lock className="h-4 w-4 text-[#C7EF52]" />
              </div>
              <h3 className="mt-2 text-2xl font-extrabold tracking-tight text-[#FFFFFF]">
                Zero raw patient IDs exposed.
              </h3>
              <p className="mt-2 text-xs leading-relaxed text-[#E9E7DF]/80">
                All direct identifiers are stripped prior to DuckDB analytical storage. Counts strictly between 1 and 9 are suppressed across every aggregate endpoint.
              </p>

              <div className="mt-5 space-y-2.5 font-mono text-xs">
                <div className="flex items-center justify-between rounded-lg border border-[#E9E7DF]/20 bg-[#FFFFFF]/5 px-3.5 py-2.5">
                  <span className="text-[#E9E7DF]/75">Pseudonymization</span>
                  <span className="font-semibold text-[#C7EF52]">
                    {privacy?.pseudonymization_algorithm ?? "HMAC-SHA256"}
                  </span>
                </div>
                <div className="flex items-center justify-between rounded-lg border border-[#E9E7DF]/20 bg-[#FFFFFF]/5 px-3.5 py-2.5">
                  <span className="text-[#E9E7DF]/75">Format Verified</span>
                  <span className="font-semibold text-[#FFFFFF]">
                    {privacy?.pseudonym_format_valid ? "SYN-<16-HEX> OK" : "Pending"}
                  </span>
                </div>
                <div className="flex items-center justify-between rounded-lg border border-[#E9E7DF]/20 bg-[#FFFFFF]/5 px-3.5 py-2.5">
                  <span className="text-[#E9E7DF]/75">Small-Cell Policy</span>
                  <span className="font-semibold text-[#FF784F]">
                    n &lt; {health?.privacy.min_cell_size ?? 10} Suppressed
                  </span>
                </div>
                <div className="flex items-center justify-between rounded-lg border border-[#E9E7DF]/20 bg-[#FFFFFF]/5 px-3.5 py-2.5">
                  <span className="text-[#E9E7DF]/75">Direct PII Columns Stripped</span>
                  <span className="font-semibold text-[#FFFFFF]">
                    {privacy?.direct_identifiers_stripped.length ?? 12} fields
                  </span>
                </div>
              </div>
            </div>

            <button
              type="button"
              onClick={() => onNavigate("privacy")}
              className="mt-6 inline-flex items-center justify-center gap-2 rounded-full border-[1.5px] border-[#C7EF52] bg-[#C7EF52] px-4 py-2 text-xs font-bold text-[#20231F] transition-transform hover:-translate-y-0.5"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              Inspect Privacy Controls
            </button>
          </div>

          {/* Dataset Volume Visualization & Table Health */}
          <div className="studio-panel rounded-2xl p-6 lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-lg font-extrabold tracking-tight text-[#20231F]">
                  Standardized Table Volumes
                </h3>
                <p className="text-xs text-[#5A5D55]">
                  Live DuckDB record counts across the four clinical CSV sources
                </p>
              </div>
              <StatusBadge
                label={`${datasets.length} Active Contracts`}
                variant="stone"
                mono
              />
            </div>

            <div className="mt-4 h-52 w-full">
              {chartData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={chartData}
                    margin={{ top: 10, right: 12, left: 0, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E9E7DF" vertical={false} />
                    <XAxis
                      dataKey="dataset"
                      tick={{ fill: "#20231F", fontSize: 11, fontFamily: "IBM Plex Mono", fontWeight: 600 }}
                      axisLine={{ stroke: "#20231F" }}
                      tickLine={false}
                    />
                    <YAxis
                      allowDecimals={false}
                      tickFormatter={(val: number) =>
                        val >= 1000000
                          ? `${(val / 1000000).toFixed(1)}M`
                          : val >= 1000
                            ? `${Math.round(val / 1000)}k`
                            : String(val)
                      }
                      tick={{ fill: "#5A5D55", fontSize: 11, fontFamily: "IBM Plex Mono" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      cursor={{ fill: "#F5F2EA" }}
                      formatter={(val: number) => [val.toLocaleString(), "Accepted Rows"]}
                      contentStyle={{
                        backgroundColor: "#FFFFFF",
                        borderColor: "#20231F",
                        borderWidth: "1.5px",
                        borderRadius: "10px",
                        fontSize: "12px",
                        fontFamily: "IBM Plex Mono",
                      }}
                    />
                    <Bar dataKey="records" radius={[6, 6, 0, 0]}>
                      {chartData.map((entry, idx) => (
                        <Cell
                          key={entry.dataset}
                          fill={CHART_COLORS[idx % CHART_COLORS.length]}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="flex h-full items-center justify-center rounded-xl border border-dashed border-[#20231F] text-xs text-[#5A5D55]">
                  Awaiting telemetry
                </div>
              )}
            </div>

            <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2">
              {datasets.map((ds) => (
                <div
                  key={ds.dataset_name}
                  className="flex items-center justify-between rounded-xl border-[1.5px] border-[#20231F] bg-[#F5F2EA] px-4 py-3"
                >
                  <div>
                    <p className="font-mono text-xs font-bold text-[#20231F]">
                      {ds.expected_filename}
                    </p>
                    <p className="mt-0.5 text-[11px] text-[#5A5D55]">
                      {ds.required_columns.slice(0, 3).join(" · ")}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="font-mono text-sm font-bold text-[#3457E8]">
                      {ds.row_count.toLocaleString()}
                    </p>
                    <p className="font-mono text-[10px] uppercase text-[#5A5D55]">
                      {ds.row_count > 0 ? "standardized" : "pending"}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* 03 // Recent Pipeline Activity */}
      <section className="space-y-5">
        <EditorialDivider
          index="02"
          title="Recent Pipeline Activity"
          subtitle="DuckDB ingestion_runs execution ledger"
          rightSlot={
            <span className="inline-flex items-center gap-1.5 font-mono text-xs text-[#5A5D55]">
              <Database className="h-3.5 w-3.5 text-[#3457E8]" />
              {overview?.duckdb_storage_mode ?? "in_memory"}
            </span>
          }
        />

        {overview && overview.recent_runs.length > 0 ? (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {overview.recent_runs.map((run, idx) => (
              <div
                key={run.run_id}
                className={`rounded-2xl border-[1.5px] border-[#20231F] p-5 ${
                  idx === 0 ? "bg-[#FFFFFF] shadow-editorial" : "bg-[#E9E7DF]/60"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-xs font-bold text-[#3457E8]">
                    {run.run_id}
                  </span>
                  <StatusBadge
                    label={idx === 0 ? "Latest Run" : run.status}
                    variant={idx === 0 ? "lime" : "stone"}
                    mono
                  />
                </div>
                <p className="mt-2 text-xs text-[#5A5D55]">
                  Source folder: <span className="font-mono text-[#20231F]">{run.source_label}</span>
                </p>
                <div className="mt-4 grid grid-cols-3 gap-2 border-t border-[#20231F]/20 pt-3 font-mono text-xs">
                  <div>
                    <span className="block text-[10px] uppercase text-[#5A5D55]">Read</span>
                    <span className="font-bold">{run.total_rows_read.toLocaleString()}</span>
                  </div>
                  <div>
                    <span className="block text-[10px] uppercase text-[#5A5D55]">Accepted</span>
                    <span className="font-bold text-[#3457E8]">{run.total_rows_accepted.toLocaleString()}</span>
                  </div>
                  <div>
                    <span className="block text-[10px] uppercase text-[#5A5D55]">Rejected</span>
                    <span className="font-bold text-[#FF784F]">{run.total_rows_rejected.toLocaleString()}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <EmptyStatePanel
            icon={<FileSpreadsheet className="h-5 w-5" />}
            title="No clinical ingestion runs recorded yet"
            description="Open Data Ingestion or execute the CLI pipeline to stream an external CSV bundle into DuckDB."
            codeHint="python -m app.pipeline.run --input-dir C:\Users\Hp\synterra-data"
          />
        )}
      </section>
    </div>
  );
};
