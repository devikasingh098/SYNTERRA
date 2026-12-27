import React from "react";
import { AlertTriangle, KeyRound, Lock, ShieldCheck } from "lucide-react";
import { EditorialDivider } from "../components/EditorialDivider";
import { StatusBadge } from "../components/StatusBadge";
import type { HealthResponse, PrivacyReportResponse } from "../lib/types";

interface PrivacyPageProps {
  health: HealthResponse | null;
  privacy: PrivacyReportResponse | null;
}

export const PrivacyPage: React.FC<PrivacyPageProps> = ({ health, privacy }) => {
  const threshold = privacy?.min_cell_size ?? health?.privacy.min_cell_size ?? 10;

  return (
    <div className="space-y-10">
      {/* Dark Governance Hero */}
      <section className="studio-panel-dark rounded-2xl p-6 sm:p-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <StatusBadge label="PRIVACY GOVERNANCE LAYER" variant="lime" mono />
          <StatusBadge
            label={
              privacy?.secret_key_configured
                ? "HMAC Secret Key Active"
                : "Secret Key Missing"
            }
            variant={privacy?.secret_key_configured ? "cobalt" : "tangerine"}
            mono
          />
        </div>

        <div className="mt-6 grid grid-cols-1 gap-8 lg:grid-cols-12">
          <div className="lg:col-span-6">
            <h1 className="text-3xl font-extrabold tracking-tight text-[#FFFFFF] sm:text-4xl">
              Identity Protection &amp; Output Suppression
            </h1>
            <p className="mt-3 text-sm leading-relaxed text-[#E9E7DF]/80">
              Direct patient identifiers never persist in standardized DuckDB tables, API responses, or logs. Cross-table linkage relies exclusively on keyed deterministic pseudonyms paired with strict aggregate suppression.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 lg:col-span-6">
            <div className="rounded-xl border border-[#E9E7DF]/25 bg-[#FFFFFF]/5 p-4">
              <p className="font-mono text-[10px] uppercase tracking-wider text-[#C7EF52]">
                Pseudonymized
              </p>
              <p className="mt-2 font-mono text-3xl font-bold text-[#FFFFFF]">
                {(privacy?.standardized_patient_count ?? 0).toLocaleString()}
              </p>
              <p className="mt-1 font-mono text-[11px] text-[#E9E7DF]/70">
                {privacy?.pseudonym_format_valid ? "SYN-* Verified" : "Pending check"}
              </p>
            </div>

            <div className="rounded-xl border border-[#E9E7DF]/25 bg-[#FFFFFF]/5 p-4">
              <p className="font-mono text-[10px] uppercase tracking-wider text-[#C7EF52]">
                Cell Guard
              </p>
              <p className="mt-2 font-mono text-3xl font-bold text-[#C7EF52]">
                n &ge; {threshold}
              </p>
              <p className="mt-1 font-mono text-[11px] text-[#E9E7DF]/70">
                1–{threshold - 1} suppressed
              </p>
            </div>

            <div className="rounded-xl border border-[#FF784F]/60 bg-[#FF784F]/15 p-4">
              <p className="font-mono text-[10px] uppercase tracking-wider text-[#FF784F]">
                Quarantine Store
              </p>
              <p className="mt-2 font-mono text-3xl font-bold text-[#FFFFFF]">
                {(privacy?.restricted_quarantine_rows ?? 0).toLocaleString()}
              </p>
              <p className="mt-1 font-mono text-[11px] text-[#E9E7DF]/75">
                Backend-isolated only
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* 01 // Direct Identifiers & Mechanisms */}
      <section className="space-y-5">
        <EditorialDivider
          index="01"
          title="Direct Identifier Stripping & Keyed Linkage"
          subtitle="Schema isolation enforced before analytical persistence"
        />

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="studio-panel rounded-2xl p-6 lg:col-span-7">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-extrabold text-[#20231F]">
                Stripped Direct Identifiers
              </h3>
              <StatusBadge
                label={`${privacy?.direct_identifiers_stripped.length ?? 12} Columns Removed`}
                variant="tangerine"
                mono
              />
            </div>
            <p className="mt-1.5 text-xs text-[#5A5D55]">
              Removed from <code className="font-mono text-[#20231F]">patients.csv</code> prior to writing <code className="font-mono text-[#3457E8]">patients_standardized</code>:
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              {(privacy?.direct_identifiers_stripped ?? []).map((field) => (
                <span
                  key={field}
                  className="rounded-lg border-[1.5px] border-[#20231F] bg-[#F5F2EA] px-3 py-1.5 font-mono text-xs font-semibold text-[#20231F]"
                >
                  {field}
                </span>
              ))}
            </div>
          </div>

          <div className="studio-panel-stone flex flex-col justify-between rounded-2xl p-6 lg:col-span-5">
            <div>
              <div className="flex items-center gap-2 font-mono text-xs font-bold uppercase tracking-wider text-[#3457E8]">
                <KeyRound className="h-4 w-4" />
                {privacy?.pseudonymization_algorithm ?? "HMAC-SHA256"} Linkage
              </div>
              <p className="mt-2.5 text-xs leading-relaxed text-[#20231F]">
                Raw patient keys are mapped via <code className="font-mono">SYNTERRA_PSEUDONYM_SALT</code> to <code className="font-mono font-bold text-[#3457E8]">{privacy?.pseudonym_format ?? "SYN-<16-HEX>"}</code>. The transient raw-to-pseudonym mapping exists only in temporary memory during the transaction and is dropped before commit.
              </p>
            </div>

            <div className="mt-5 space-y-2 font-mono text-xs">
              <div className="flex items-center justify-between rounded-lg border border-[#20231F] bg-[#FFFFFF] px-3 py-2">
                <span>Deterministic across reruns</span>
                <ShieldCheck className="h-4 w-4 text-[#3457E8]" />
              </div>
              <div className="flex items-center justify-between rounded-lg border border-[#20231F] bg-[#FFFFFF] px-3 py-2">
                <span>Log field redaction</span>
                <Lock className="h-4 w-4 text-[#3457E8]" />
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 02 // Protection Rules & Governance Disclaimer */}
      <section className="space-y-5">
        <EditorialDivider
          index="02"
          title="Protection Mechanisms & Limitations"
          subtitle="Clear boundary between keyed pseudonymization and formal anonymization"
        />

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="studio-panel rounded-2xl p-6 lg:col-span-5">
            <h3 className="text-base font-extrabold text-[#20231F]">
              Runtime Suppression Rules
            </h3>
            <ul className="mt-4 space-y-3 text-xs text-[#5A5D55]">
              <li className="rounded-xl border border-[#20231F]/20 bg-[#F5F2EA] p-3">
                <span className="font-bold text-[#20231F]">01 · Small-Cell Suppression:</span>{" "}
                Any non-zero aggregate count strictly below {threshold} returns{" "}
                <code className="font-mono text-[#20231F]">&lt;{threshold} (suppressed)</code> with <code className="font-mono">value: null</code>.
              </li>
              <li className="rounded-xl border border-[#20231F]/20 bg-[#F5F2EA] p-3">
                <span className="font-bold text-[#20231F]">02 · Individual-Isolation Block:</span>{" "}
                Queries requesting patient IDs, filtering on a single pseudonym, or using <code className="font-mono">limit &lt; 10</code> are rejected with <code className="font-mono">HTTP 403</code>.
              </li>
              <li className="rounded-xl border border-[#20231F]/20 bg-[#F5F2EA] p-3">
                <span className="font-bold text-[#20231F]">03 · Quarantine Isolation:</span>{" "}
                Raw rejected lab units/values stay inside <code className="font-mono">restricted_audit_quarantine</code> and are never serialized to frontend tables.
              </li>
            </ul>
          </div>

          <div className="rounded-2xl border-[1.5px] border-[#20231F] bg-[#FF784F] p-6 text-[#20231F] shadow-editorial lg:col-span-7">
            <div className="flex items-center gap-2.5">
              <AlertTriangle className="h-5 w-5 shrink-0" />
              <h3 className="text-base font-extrabold uppercase tracking-wide">
                Pseudonymization Is Not Guaranteed Anonymization
              </h3>
            </div>
            <p className="mt-3 text-sm font-medium leading-relaxed">
              {privacy?.anonymization_disclaimer ??
                "Keyed HMAC-SHA256 replaces direct identifiers with stable pseudonyms for longitudinal linkage. Pseudonymization reduces re-identification risk but is NOT guaranteed anonymization; small-cell suppression (n < 10) and restricted audit isolation remain mandatory."}
            </p>
            <div className="mt-5 rounded-xl border-[1.5px] border-[#20231F] bg-[#FFFFFF] p-4 text-xs leading-relaxed text-[#20231F]">
              <strong>Implemented Protections vs. Remaining Limitations:</strong> SYNTERRA enforces small-cell suppression (n &lt; {threshold}), complementary suppression on stratified buckets, parent&rarr;child sequential differencing blocking, session-comparison overlap warnings, individual-isolation refusal (HTTP 403), and CSV formula-injection escaping. However, arbitrary cross-session differencing across unrelated queries is <strong>not</strong> fully prevented without stateful differential-privacy noise (see <code className="font-mono">docs/design-decisions-and-limitations.md</code>).
            </div>
          </div>
        </div>
      </section>
    </div>
  );
};
