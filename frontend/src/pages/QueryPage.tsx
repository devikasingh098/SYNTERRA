import React, { useState } from "react";
import { Loader2, Search, ShieldAlert } from "lucide-react";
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
import { ResearchAgentStudio } from "../components/ResearchAgentStudio";
import { StatusBadge } from "../components/StatusBadge";
import { runCohortQuery } from "../lib/api";
import type { CohortQueryResponse, ResearchSummaryResponse } from "../lib/types";

interface QueryPageProps {
  research: ResearchSummaryResponse | null;
}

export const QueryPage: React.FC<QueryPageProps> = ({ research }) => {
  const [conditionKeyword, setConditionKeyword] = useState("Diabetes");
  const [medicationGeneric, setMedicationGeneric] = useState("metformin");
  const [gender, setGender] = useState("");
  const [hba1cMin, setHba1cMin] = useState("5.7");
  const [groupBy, setGroupBy] = useState("hba1c_band");
  const [running, setRunning] = useState(false);
  const [queryResult, setQueryResult] = useState<CohortQueryResponse | null>(null);
  const [queryError, setQueryError] = useState<string | null>(null);
  const [guardDemoResult, setGuardDemoResult] = useState<string | null>(null);

  const handleRunCohort = async (e: React.FormEvent) => {
    e.preventDefault();
    setRunning(true);
    setQueryError(null);
    try {
      const parsedMin = hba1cMin.trim() ? Number(hba1cMin) : null;
      const res = await runCohortQuery({
        condition_keyword: conditionKeyword.trim() || null,
        medication_generic: medicationGeneric.trim() || null,
        gender: gender.trim() || null,
        hba1c_min: parsedMin !== null && !Number.isNaN(parsedMin) ? parsedMin : null,
        group_by: groupBy,
        limit: 20,
      });
      setQueryResult(res);
    } catch (err) {
      setQueryError(err instanceof Error ? err.message : "Query execution failed.");
    } finally {
      setRunning(false);
    }
  };

  const handleTestIsolationBlock = async () => {
    setGuardDemoResult(null);
    try {
      await runCohortQuery({
        group_by: "gender",
        include_patient_ids: true,
        limit: 20,
      });
    } catch (err) {
      setGuardDemoResult(
        err instanceof Error
          ? `Blocked (HTTP 403): ${err.message}`
          : "Blocked by privacy guard.",
      );
    }
  };

  const rq = research?.research_question;
  const hba1cChartData = (research?.hba1c_bands ?? []).map((b) => ({
    band: b.label,
    patients: b.patient_count.value ?? 0,
  }));

  return (
    <div className="space-y-10">
      {/* Primary Research Question Feature Banner */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="studio-panel-cobalt rounded-2xl p-6 sm:p-8 lg:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <StatusBadge label="PRIMARY RESEARCH QUESTION" variant="lime" mono />
            <span className="font-mono text-xs text-[#FFFFFF]/85">
              DuckDB Aggregate · Zero Row Leakage
            </span>
          </div>
          <h1 className="mt-4 text-2xl font-extrabold leading-snug tracking-tight text-[#FFFFFF] sm:text-3xl">
            {rq?.question ??
              "How many patients aged 18 or over when they started metformin, with type 2 diabetes (SNOMED 44054006), had at least one HbA1c above 5.7% after their first metformin date?"}
          </h1>

          <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-[#FFFFFF]/30 bg-[#FFFFFF]/10 p-4">
              <p className="font-mono text-[10px] uppercase text-[#FFFFFF]/80">
                SNOMED 44054006
              </p>
              <p className="mt-1 font-mono text-2xl font-bold text-[#FFFFFF]">
                {rq ? rq.t2d_patients.display : "0"}
              </p>
              <p className="text-[11px] text-[#FFFFFF]/80">Type 2 diabetes</p>
            </div>
            <div className="rounded-xl border border-[#FFFFFF]/30 bg-[#FFFFFF]/10 p-4">
              <p className="font-mono text-[10px] uppercase text-[#FFFFFF]/80">
                Metformin (&ge;18y)
              </p>
              <p className="mt-1 font-mono text-2xl font-bold text-[#FFFFFF]">
                {rq ? rq.adult_t2d_metformin_patients.display : "0"}
              </p>
              <p className="text-[11px] text-[#FFFFFF]/80">Adults starting metformin</p>
            </div>
            <div className="rounded-xl border-[1.5px] border-[#20231F] bg-[#C7EF52] p-4 text-[#20231F]">
              <p className="font-mono text-[10px] font-bold uppercase">
                Final Answer
              </p>
              <p className="mt-1 font-mono text-3xl font-extrabold">
                {rq ? rq.elevated_hba1c_after_metformin_patients.display : "0"}
              </p>
              <p className="text-[11px] font-semibold">HbA1c &gt; 5.7% post-start</p>
            </div>
          </div>
        </div>

        {/* Methodology Block */}
        <div className="studio-panel-stone flex flex-col justify-between rounded-2xl p-6 lg:col-span-4">
          <div>
            <p className="font-mono text-[11px] font-bold uppercase tracking-wider text-[#3457E8]">
              Calculation Methodology
            </p>
            <ul className="mt-3 space-y-2.5 text-xs leading-relaxed text-[#20231F]">
              <li>
                <strong>1. Diagnosis:</strong> Distinct <code className="font-mono">patient_pseudonym</code> with <code className="font-mono">44054006</code> on any date.
              </li>
              <li>
                <strong>2. Index Date:</strong> Earliest <code className="font-mono">START</code> date of normalized <code className="font-mono">metformin</code>.
              </li>
              <li>
                <strong>3. Age Check:</strong> <code className="font-mono">first_metformin &gt;= birth_date + 18y</code> using calendar dates as written.
              </li>
              <li>
                <strong>4. Outcome:</strong> <code className="font-mono">LOINC 4548-4 &gt; 5.7%</code> on strictly later day (<code className="font-mono">&gt;</code>).
              </li>
            </ul>
          </div>
          <div className="mt-4 rounded-xl border border-[#20231F] bg-[#FFFFFF] px-3.5 py-2.5 font-mono text-[11px] text-[#5A5D55]">
            Mean cohort HbA1c: <strong className="text-[#20231F]">{research?.hba1c_mean_pct ?? "—"}%</strong>
          </div>
        </div>
      </section>

      {!research?.has_data ? (
        <EmptyStatePanel
          icon={<Search className="h-5 w-5" />}
          title="Research Query Workbench Initialized"
          description="Ingest a clinical CSV folder via Data Ingestion or CLI to run aggregate cohort queries."
        />
      ) : (
        <>
          {/* 01 // Clinical Research Intelligence Agent */}
          <section className="space-y-5">
            <EditorialDivider
              index="01"
              title="Clinical Research Intelligence Agent"
              subtitle="Natural language → audited concept mapping → validated DuckDB execution"
            />
            <ResearchAgentStudio />
          </section>

          {/* 02 // Interactive Query Builder + Live Results */}
          <section className="space-y-5">
            <EditorialDivider
              index="02"
              title="Direct Cohort Filter Builder"
              subtitle={`Aggregate queries in DuckDB with n < ${research.min_cell_size} small-cell suppression`}
              rightSlot={<StatusBadge label={`k >= ${research.min_cell_size} Enforced`} variant="lime" mono />}
            />

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <form
                onSubmit={handleRunCohort}
                className="studio-panel space-y-4 rounded-2xl p-6 lg:col-span-5"
              >
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <label className="block font-mono text-[10px] font-semibold uppercase tracking-wider text-[#5A5D55]">
                      Condition Keyword
                    </label>
                    <input
                      type="text"
                      value={conditionKeyword}
                      onChange={(e) => setConditionKeyword(e.target.value)}
                      placeholder="e.g. Diabetes"
                      className="mt-1.5 h-10 w-full rounded-xl border-[1.5px] border-[#20231F] bg-[#F5F2EA] px-3 text-xs font-medium text-[#20231F] focus:bg-[#FFFFFF] focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="block font-mono text-[10px] font-semibold uppercase tracking-wider text-[#5A5D55]">
                      Medication Generic
                    </label>
                    <input
                      type="text"
                      value={medicationGeneric}
                      onChange={(e) => setMedicationGeneric(e.target.value)}
                      placeholder="e.g. metformin"
                      className="mt-1.5 h-10 w-full rounded-xl border-[1.5px] border-[#20231F] bg-[#F5F2EA] px-3 text-xs font-medium text-[#20231F] focus:bg-[#FFFFFF] focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="block font-mono text-[10px] font-semibold uppercase tracking-wider text-[#5A5D55]">
                      Min HbA1c (%)
                    </label>
                    <input
                      type="number"
                      step="0.1"
                      value={hba1cMin}
                      onChange={(e) => setHba1cMin(e.target.value)}
                      placeholder="5.7"
                      className="mt-1.5 h-10 w-full rounded-xl border-[1.5px] border-[#20231F] bg-[#F5F2EA] px-3 font-mono text-xs font-medium text-[#20231F] focus:bg-[#FFFFFF] focus:outline-none"
                    />
                  </div>

                  <div>
                    <label className="block font-mono text-[10px] font-semibold uppercase tracking-wider text-[#5A5D55]">
                      Gender
                    </label>
                    <select
                      value={gender}
                      onChange={(e) => setGender(e.target.value)}
                      className="mt-1.5 h-10 w-full rounded-xl border-[1.5px] border-[#20231F] bg-[#F5F2EA] px-3 text-xs font-medium text-[#20231F] focus:bg-[#FFFFFF] focus:outline-none"
                    >
                      <option value="">All</option>
                      <option value="M">M</option>
                      <option value="F">F</option>
                    </select>
                  </div>
                </div>

                <div>
                  <label className="block font-mono text-[10px] font-semibold uppercase tracking-wider text-[#5A5D55]">
                    Group By Dimension
                  </label>
                  <select
                    value={groupBy}
                    onChange={(e) => setGroupBy(e.target.value)}
                    className="mt-1.5 h-10 w-full rounded-xl border-[1.5px] border-[#20231F] bg-[#F5F2EA] px-3 text-xs font-medium text-[#20231F] focus:bg-[#FFFFFF] focus:outline-none"
                  >
                    <option value="hba1c_band">HbA1c Clinical Band</option>
                    <option value="gender">Gender</option>
                    <option value="state">State</option>
                    <option value="medication_generic">Medication Generic</option>
                  </select>
                </div>

                <div className="flex flex-col gap-2.5 pt-2">
                  <button
                    type="submit"
                    disabled={running}
                    className="studio-btn-primary inline-flex w-full items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold disabled:opacity-50"
                  >
                    {running ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Search className="h-3.5 w-3.5" />
                    )}
                    Execute Aggregate Query
                  </button>

                  <button
                    type="button"
                    onClick={handleTestIsolationBlock}
                    className="studio-btn-secondary inline-flex w-full items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold"
                  >
                    <ShieldAlert className="h-3.5 w-3.5 text-[#FF784F]" />
                    Verify Individual-Isolation Block
                  </button>
                </div>

                {queryError && (
                  <div className="rounded-xl border border-[#20231F] bg-[#FF784F] p-3 text-xs font-semibold text-[#20231F]">
                    {queryError}
                  </div>
                )}

                {guardDemoResult && (
                  <div className="rounded-xl border-[1.5px] border-[#20231F] bg-[#20231F] p-3 font-mono text-xs text-[#C7EF52]">
                    {guardDemoResult}
                  </div>
                )}
              </form>

              {/* Right: Aggregate Results & Suppression Feedback */}
              <div className="studio-panel flex flex-col justify-between rounded-2xl p-6 lg:col-span-7">
                {!queryResult ? (
                  <div className="studio-grid-bg flex h-full min-h-[260px] flex-col items-center justify-center rounded-xl border border-dashed border-[#20231F] p-8 text-center">
                    <p className="text-sm font-bold text-[#20231F]">
                      Configure cohort filters and click &ldquo;Execute Aggregate Query&rdquo;
                    </p>
                    <p className="mt-1 max-w-md text-xs text-[#5A5D55]">
                      Results return grouped patient totals with automatic small-cell suppression when any slice holds 1–{research.min_cell_size - 1} individuals.
                    </p>
                  </div>
                ) : (
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-3 border-b-[1.5px] border-[#20231F] pb-4">
                      <div>
                        <p className="font-mono text-[10px] uppercase text-[#5A5D55]">
                          Matching Cohort Total
                        </p>
                        <p className="font-mono text-3xl font-extrabold text-[#3457E8]">
                          {queryResult.total_matching_patients.value !== null
                            ? queryResult.total_matching_patients.value.toLocaleString()
                            : queryResult.total_matching_patients.display}
                        </p>
                      </div>
                      <StatusBadge
                        label={`Suppressed buckets: ${queryResult.suppressed_bucket_count}`}
                        variant={queryResult.suppressed_bucket_count > 0 ? "tangerine" : "lime"}
                        mono
                      />
                    </div>

                    <div className="mt-4 space-y-2.5">
                      {queryResult.buckets.map((b) => (
                        <div
                          key={b.label}
                          className="flex items-center justify-between rounded-xl border-[1.5px] border-[#20231F] bg-[#F5F2EA] px-4 py-3"
                        >
                          <span className="text-xs font-bold text-[#20231F]">{b.label}</span>
                          {b.patient_count.suppressed ? (
                            <StatusBadge label={b.patient_count.display} variant="tangerine" mono />
                          ) : (
                            <span className="font-mono text-sm font-extrabold text-[#3457E8]">
                              {b.patient_count.value !== null
                                ? b.patient_count.value.toLocaleString()
                                : b.patient_count.display}
                            </span>
                          )}
                        </div>
                      ))}
                    </div>

                    <div className="mt-4 rounded-xl border border-[#20231F]/20 bg-[#E9E7DF]/60 px-3.5 py-2.5 text-[11px] leading-relaxed text-[#5A5D55]">
                      <strong className="text-[#20231F]">Cohort Explorer vs. Primary Question:</strong>{" "}
                      This explorer filters across any matching condition text (e.g. &ldquo;Diabetes&rdquo; or &ldquo;Prediabetes&rdquo;) and HbA1c values on any date, whereas the Primary Research Question above enforces strict SNOMED <code className="font-mono">44054006</code>, age &ge; 18 at first metformin start, and <code className="font-mono">HbA1c &gt; 5.7%</code> strictly after that date.
                    </div>
                  </div>
                )}
              </div>
            </div>
          </section>

          {/* 03 // Cohort HbA1c Distribution & Top Generic Medications */}
          <section className="space-y-5">
            <EditorialDivider
              index="03"
              title="Population Distribution & Normalized Therapeutics"
              subtitle="Suppressed wherever cohort cells fall below 10"
            />

            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <div className="studio-panel rounded-2xl p-6 lg:col-span-6">
                <h3 className="text-base font-extrabold text-[#20231F]">
                  Latest HbA1c (LOINC 4548-4) Bands
                </h3>
                <p className="mt-0.5 text-xs text-[#5A5D55]">
                  Distinct patients stratified by NGSP % clinical threshold
                </p>

                <div className="mt-4 h-60 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={hba1cChartData} margin={{ top: 10, right: 28, left: 4, bottom: 8 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E9E7DF" vertical={false} />
                      <XAxis
                        dataKey="band"
                        padding={{ left: 24, right: 24 }}
                        tick={{ fill: "#20231F", fontSize: 10, fontFamily: "IBM Plex Mono" }}
                        axisLine={{ stroke: "#20231F" }}
                        tickLine={false}
                      />
                      <YAxis
                        allowDecimals={false}
                        tick={{ fill: "#5A5D55", fontSize: 11, fontFamily: "IBM Plex Mono" }}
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
                      <Bar dataKey="patients" fill="#3457E8" maxBarSize={72} radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="studio-panel rounded-2xl p-6 lg:col-span-6">
                <h3 className="text-base font-extrabold text-[#20231F]">
                  Top Normalized Generic Medications
                </h3>
                <p className="mt-0.5 text-xs text-[#5A5D55]">
                  Grouped by verified active ingredient (n &ge; {research.min_cell_size})
                </p>
                <div className="mt-4 space-y-2">
                  {research.top_medications.slice(0, 7).map((med, i) => (
                    <div
                      key={med.label}
                      className="flex items-center justify-between rounded-xl border border-[#20231F]/25 bg-[#F5F2EA] px-3.5 py-2 text-xs"
                    >
                      <div className="flex items-center gap-2.5">
                        <span className="font-mono text-[10px] font-bold text-[#5A5D55]">
                          {String(i + 1).padStart(2, "0")}
                        </span>
                        <span className="font-bold text-[#20231F]">{med.label}</span>
                      </div>
                      <div className="flex items-center gap-4 font-mono">
                        <span className="font-bold text-[#3457E8]">
                          {med.patient_count.value !== null
                            ? med.patient_count.value.toLocaleString()
                            : med.patient_count.display}{" "}
                          pts
                        </span>
                        <span className="text-[#5A5D55]">
                          {med.record_count.value !== null
                            ? med.record_count.value.toLocaleString()
                            : med.record_count.display}{" "}
                          rx
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  );
};
