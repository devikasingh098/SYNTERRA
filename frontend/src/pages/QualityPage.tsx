import React from "react";
import { CheckCircle2, FileWarning } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { EditorialDivider } from "../components/EditorialDivider";
import { EmptyStatePanel } from "../components/EmptyStatePanel";
import { StatusBadge } from "../components/StatusBadge";
import type { QualityReportResponse } from "../lib/types";

interface QualityPageProps {
  quality: QualityReportResponse | null;
}

const QUALITY_RULES = [
  {
    code: "DATE-01",
    rule: "Calendar-Date Normalization",
    scope: "BIRTHDATE, DEATHDATE, START, STOP, DATE",
    behavior:
      "Extracts YYYY-MM-DD calendar dates directly as written without timezone day-shifts; rejects impossible dates or stop < start.",
  },
  {
    code: "MED-02",
    rule: "Verified Generic Medication Mapping",
    scope: "medications.csv (RxNorm + Description)",
    behavior:
      "Maps verified RxNorm codes to lowercase generic active ingredients and strips dosage/formulation suffixes deterministically.",
  },
  {
    code: "LAB-03",
    rule: "HbA1c Unit Standardization (LOINC 4548-4)",
    scope: "observations.csv",
    behavior:
      "Retains % directly, converts mmol/mol via 0.09148 * val + 2.152, and quarantines unsupported units in restricted audit storage.",
  },
  {
    code: "FK-04",
    rule: "Deterministic Deduplication & Referential Integrity",
    scope: "All 4 CSV datasets",
    behavior:
      "Removes exact duplicate events and verifies every clinical row links to a valid pseudonymized patient.",
  },
];

export const QualityPage: React.FC<QualityPageProps> = ({ quality }) => {
  const hasRun = Boolean(quality?.has_run);
  const rejections = quality?.rejection_breakdown ?? [];
  const yieldPct =
    hasRun && quality!.total_rows_read > 0
      ? ((quality!.total_rows_accepted / quality!.total_rows_read) * 100).toFixed(3)
      : "0.000";

  return (
    <div className="space-y-10">
      {/* Header + 4 Color-Blocked Quality Signals */}
      <section className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <StatusBadge label="QUALITY INTELLIGENCE" variant="stone" mono />
            <h1 className="mt-3 text-3xl font-extrabold tracking-tight text-[#20231F] sm:text-4xl">
              Data Quality & Normalization Audit
            </h1>
            <p className="mt-1.5 text-sm text-[#5A5D55]">
              Exact accounting of accepted, deduplicated, missing, invalid-date, and unit-quarantined clinical records.
            </p>
          </div>
          {hasRun && (
            <StatusBadge
              label={`${quality!.run_id} · ${quality!.duration_seconds}s`}
              variant="lime"
              mono
            />
          )}
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <div className="studio-panel-cobalt rounded-2xl p-5">
            <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-[#FFFFFF]/80">
              Acceptance Yield
            </p>
            <p className="mt-2 font-mono text-4xl font-bold text-[#C7EF52]">
              {yieldPct}%
            </p>
            <p className="mt-1.5 font-mono text-xs text-[#FFFFFF]/85">
              {hasRun
                ? `${quality!.total_rows_accepted.toLocaleString()} / ${quality!.total_rows_read.toLocaleString()}`
                : "0 / 0 rows"}
            </p>
          </div>

          <div className="studio-panel rounded-2xl p-5">
            <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-[#5A5D55]">
              Duplicates Removed
            </p>
            <p className="mt-2 font-mono text-4xl font-bold text-[#20231F]">
              {(quality?.duplicate_count ?? 0).toLocaleString()}
            </p>
            <p className="mt-1.5 text-xs text-[#5A5D55]">
              Deterministic event deduplication
            </p>
          </div>

          <div className="studio-panel rounded-2xl bg-[#FF784F]/20 p-5">
            <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-[#20231F]">
              Date &amp; Unit Rejections
            </p>
            <p className="mt-2 font-mono text-4xl font-bold text-[#20231F]">
              {((quality?.invalid_date_count ?? 0) + (quality?.unsupported_unit_count ?? 0)).toLocaleString()}
            </p>
            <p className="mt-1.5 font-mono text-xs text-[#20231F]">
              dates: {quality?.invalid_date_count ?? 0} · units: {quality?.unsupported_unit_count ?? 0}
            </p>
          </div>

          <div className="studio-panel-dark rounded-2xl p-5">
            <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.08em] text-[#C7EF52]">
              Missing &amp; Orphan FK
            </p>
            <p className="mt-2 font-mono text-4xl font-bold text-[#FFFFFF]">
              {((quality?.missing_value_count ?? 0) + (quality?.unknown_patient_count ?? 0)).toLocaleString()}
            </p>
            <p className="mt-1.5 font-mono text-xs text-[#E9E7DF]/75">
              missing: {quality?.missing_value_count ?? 0} · unknown FK: {quality?.unknown_patient_count ?? 0}
            </p>
          </div>
        </div>
      </section>

      {hasRun ? (
        <>
          {/* 01 // Rejection Storytelling & Normalization Totals */}
          <section className="space-y-5">
            <EditorialDivider
              index="01"
              title="Rejection Intelligence & Normalization Totals"
              subtitle="Zero patient identifiers are exposed in any rejection metric"
            />

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <div className="studio-panel rounded-2xl p-6 lg:col-span-7">
                <h3 className="text-base font-extrabold text-[#20231F]">
                  Rejection Volume by Reason Code
                </h3>
                <p className="mt-0.5 text-xs text-[#5A5D55]">
                  Every quarantined row logged by source file and processing stage
                </p>

                <div className="mt-5 h-56 w-full">
                  {rejections.length > 0 ? (
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={rejections}
                        layout="vertical"
                        margin={{ top: 4, right: 20, left: 10, bottom: 4 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#E9E7DF" horizontal={false} />
                        <XAxis
                          type="number"
                          allowDecimals={false}
                          tick={{ fill: "#5A5D55", fontSize: 11, fontFamily: "IBM Plex Mono" }}
                          axisLine={{ stroke: "#20231F" }}
                          tickLine={false}
                        />
                        <YAxis
                          type="category"
                          dataKey="reason_code"
                          width={195}
                          tick={{ fill: "#20231F", fontSize: 10, fontFamily: "IBM Plex Mono", fontWeight: 600 }}
                          axisLine={false}
                          tickLine={false}
                        />
                        <Tooltip
                          cursor={{ fill: "#F5F2EA" }}
                          contentStyle={{
                            backgroundColor: "#FFFFFF",
                            borderColor: "#20231F",
                            borderWidth: "1.5px",
                            borderRadius: "10px",
                            fontSize: "12px",
                            fontFamily: "IBM Plex Mono",
                          }}
                        />
                        <Bar dataKey="rejected_count" fill="#FF784F" radius={[0, 6, 6, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  ) : (
                    <div className="flex h-full items-center justify-center rounded-xl border border-dashed border-[#20231F] text-xs text-[#5A5D55]">
                      0 rejections recorded
                    </div>
                  )}
                </div>
              </div>

              <div className="studio-panel-stone flex flex-col justify-between rounded-2xl p-6 lg:col-span-5">
                <div>
                  <h3 className="text-base font-extrabold text-[#20231F]">
                    Normalization Coverage
                  </h3>
                  <p className="mt-0.5 text-xs text-[#5A5D55]">
                    Verified clinical transformations applied across standardized records
                  </p>

                  <div className="mt-5 space-y-3">
                    <div className="rounded-xl border-[1.5px] border-[#20231F] bg-[#FFFFFF] p-4">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold text-[#20231F]">
                          Generic Medications (RxNorm)
                        </span>
                        <StatusBadge label="Verified" variant="lime" mono />
                      </div>
                      <p className="mt-2 font-mono text-2xl font-bold text-[#3457E8]">
                        {quality!.normalized_meds_count.toLocaleString()}
                      </p>
                    </div>

                    <div className="rounded-xl border-[1.5px] border-[#20231F] bg-[#FFFFFF] p-4">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold text-[#20231F]">
                          HbA1c Labs (LOINC 4548-4 → %)
                        </span>
                        <StatusBadge label="NGSP %" variant="cobalt" mono />
                      </div>
                      <p className="mt-2 font-mono text-2xl font-bold text-[#20231F]">
                        {quality!.normalized_hba1c_count.toLocaleString()}
                      </p>
                    </div>
                  </div>
                </div>

                <p className="mt-4 font-mono text-[11px] text-[#5A5D55]">
                  Exact accounting verified: accepted + rejected == rows loaded
                </p>
              </div>
            </div>
          </section>

          {/* 02 // Dataset-Level Comparison Matrix (Zero Overflow) */}
          <section className="space-y-5">
            <EditorialDivider
              index="02"
              title="Dataset-Level Comparison"
              subtitle="Per-file quality, missingness, and normalization metrics"
            />

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {quality!.file_metrics.map((m) => (
                <div key={m.source_file} className="studio-panel rounded-2xl p-5">
                  <div className="flex items-center justify-between border-b border-[#20231F]/20 pb-3">
                    <span className="font-mono text-sm font-bold text-[#3457E8]">
                      {m.source_file}
                    </span>
                    <StatusBadge
                      label={
                        m.rows_rejected === 0
                          ? "100% Clean"
                          : `${m.rows_rejected.toLocaleString()} Rejected`
                      }
                      variant={m.rows_rejected === 0 ? "lime" : "tangerine"}
                      mono
                    />
                  </div>
                  <div className="mt-4 grid grid-cols-3 gap-3 font-mono text-xs sm:grid-cols-4">
                    <div>
                      <span className="block text-[10px] uppercase text-[#5A5D55]">Loaded</span>
                      <span className="font-bold">{m.rows_loaded.toLocaleString()}</span>
                    </div>
                    <div>
                      <span className="block text-[10px] uppercase text-[#5A5D55]">Accepted</span>
                      <span className="font-bold text-[#3457E8]">{m.rows_accepted.toLocaleString()}</span>
                    </div>
                    <div>
                      <span className="block text-[10px] uppercase text-[#5A5D55]">Dups</span>
                      <span className="font-bold">{m.duplicate_rows.toLocaleString()}</span>
                    </div>
                    <div>
                      <span className="block text-[10px] uppercase text-[#5A5D55]">Bad Dates</span>
                      <span className="font-bold text-[#FF784F]">{m.invalid_dates.toLocaleString()}</span>
                    </div>
                    <div>
                      <span className="block text-[10px] uppercase text-[#5A5D55]">Missing</span>
                      <span className="font-bold">{m.missing_values.toLocaleString()}</span>
                    </div>
                    <div>
                      <span className="block text-[10px] uppercase text-[#5A5D55]">Unknown FK</span>
                      <span className="font-bold">{m.unknown_patient_refs.toLocaleString()}</span>
                    </div>
                    <div>
                      <span className="block text-[10px] uppercase text-[#5A5D55]">Bad Units</span>
                      <span className="font-bold">{m.unsupported_units.toLocaleString()}</span>
                    </div>
                    <div>
                      <span className="block text-[10px] uppercase text-[#5A5D55]">Normalized</span>
                      <span className="font-bold">{m.normalized_records.toLocaleString()}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </section>
        </>
      ) : (
        <EmptyStatePanel
          icon={<FileWarning className="h-5 w-5" />}
          title="No Quality Telemetry Recorded Yet"
          description="Run the ingestion pipeline on an external clinical CSV folder to populate real dataset-level quality and rejection breakdowns."
        />
      )}

      {/* 03 // Transformation Rulebook */}
      <section className="space-y-5">
        <EditorialDivider
          index="03"
          title="Transformation Rulebook"
          subtitle="Deterministic normalization contracts applied during ingestion"
        />

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {QUALITY_RULES.map((item) => (
            <div
              key={item.code}
              className="studio-panel-flat rounded-2xl p-5"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-2 text-sm font-extrabold text-[#20231F]">
                  <CheckCircle2 className="h-4 w-4 text-[#3457E8]" />
                  {item.rule}
                </span>
                <span className="rounded bg-[#20231F] px-2 py-0.5 font-mono text-[10px] font-semibold text-[#C7EF52]">
                  {item.code}
                </span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-[#5A5D55]">
                {item.behavior}
              </p>
              <p className="mt-2.5 font-mono text-[11px] text-[#3457E8]">
                Scope: {item.scope}
              </p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
