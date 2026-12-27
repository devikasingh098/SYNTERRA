import React, { useState } from "react";
import {
  Database,
  FileCheck2,
  FlaskConical,
  LayoutDashboard,
  Menu,
  RefreshCw,
  Search,
  ShieldCheck,
  X,
} from "lucide-react";
import { BrandMark } from "../components/BrandMark";
import { StatusBadge } from "../components/StatusBadge";
import type {
  HealthResponse,
  NavigationRoute,
  QualityReportResponse,
  SystemOverviewResponse,
} from "../lib/types";

export interface NavItem {
  id: NavigationRoute;
  code: string;
  label: string;
  subtitle: string;
  icon: React.ReactNode;
}

export const NAV_ITEMS: NavItem[] = [
  {
    id: "overview",
    code: "01",
    label: "Overview",
    subtitle: "Research intelligence",
    icon: <LayoutDashboard className="h-3.5 w-3.5" />,
  },
  {
    id: "ingestion",
    code: "02",
    label: "Data Ingestion",
    subtitle: "CSV pipeline studio",
    icon: <Database className="h-3.5 w-3.5" />,
  },
  {
    id: "quality",
    code: "03",
    label: "Data Quality",
    subtitle: "Validation & audit",
    icon: <FileCheck2 className="h-3.5 w-3.5" />,
  },
  {
    id: "privacy",
    code: "04",
    label: "Privacy Center",
    subtitle: "Governance & keys",
    icon: <ShieldCheck className="h-3.5 w-3.5" />,
  },
  {
    id: "query",
    code: "05",
    label: "Research Query",
    subtitle: "Cohort workspace",
    icon: <Search className="h-3.5 w-3.5" />,
  },
  {
    id: "validation",
    code: "06",
    label: "Validation Lab",
    subtitle: "Testing studio",
    icon: <FlaskConical className="h-3.5 w-3.5" />,
  },
];

interface AppShellProps {
  activeRoute: NavigationRoute;
  onSelectRoute: (route: NavigationRoute) => void;
  health: HealthResponse | null;
  overview: SystemOverviewResponse | null;
  quality: QualityReportResponse | null;
  loading: boolean;
  error: string | null;
  onRefresh: () => void;
  children: React.ReactNode;
}

export const AppShell: React.FC<AppShellProps> = ({
  activeRoute,
  onSelectRoute,
  health,
  overview,
  quality,
  loading,
  error,
  onRefresh,
  children,
}) => {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="min-h-screen bg-[#F5F2EA] text-[#20231F]">
      {/* Studio Top Navigation Bar */}
      <header className="sticky top-0 z-40 border-b-[1.5px] border-[#20231F] bg-[#F5F2EA]/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-[1440px] items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
          {/* Brand Lockup */}
          <button
            type="button"
            onClick={() => onSelectRoute("overview")}
            className="flex items-center gap-3 text-left focus-visible:rounded-lg"
          >
            <BrandMark className="h-9 w-9 shrink-0" />
            <div>
              <div className="flex items-center gap-2">
                <span className="text-base font-extrabold tracking-[0.04em] text-[#20231F]">
                  SYNTERRA
                </span>
                <span className="rounded-full border border-[#20231F] bg-[#C7EF52] px-2 py-0.5 font-mono text-[10px] font-semibold text-[#20231F]">
                  STUDIO
                </span>
              </div>
              <p className="hidden font-mono text-[10px] uppercase tracking-[0.08em] text-[#5A5D55] sm:block">
                Clinical Research Intelligence
              </p>
            </div>
          </button>

          {/* Desktop Floating Pill Navigation */}
          <nav
            aria-label="Primary Navigation"
            className="hidden items-center gap-1 rounded-full border-[1.5px] border-[#20231F] bg-[#FFFFFF] p-1 shadow-editorial-sm xl:flex"
          >
            {NAV_ITEMS.map((item) => {
              const isActive = item.id === activeRoute;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onSelectRoute(item.id)}
                  aria-current={isActive ? "page" : undefined}
                  className={`inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1.5 text-[11px] font-semibold transition-all ${
                    isActive
                      ? "bg-[#3457E8] text-[#FFFFFF] shadow-[1px_1px_0px_#20231F]"
                      : "text-[#20231F] hover:bg-[#E9E7DF]"
                  }`}
                >
                  <span
                    className={`font-mono text-[10px] ${
                      isActive ? "text-[#C7EF52]" : "text-[#5A5D55]"
                    }`}
                  >
                    {item.code}
                  </span>
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>

          {/* Right Status + Sync */}
          <div className="flex items-center gap-2">
            <div className="hidden sm:flex sm:items-center sm:gap-2">
              {loading && !health ? (
                <StatusBadge label="Connecting..." variant="stone" mono />
              ) : error ? (
                <StatusBadge label="API Offline" variant="tangerine" mono />
              ) : health?.status === "healthy" ? (
                <StatusBadge
                  label={`DuckDB ${health.database.engine_version}`}
                  variant="lime"
                  mono
                />
              ) : (
                <StatusBadge label="Degraded" variant="tangerine" mono />
              )}
              <StatusBadge
                label={`Cell >= ${health?.privacy.min_cell_size ?? 10}`}
                variant="white"
                mono
              />
            </div>

            <button
              type="button"
              onClick={onRefresh}
              disabled={loading}
              className="studio-btn-secondary inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold disabled:opacity-50"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${loading ? "animate-spin text-[#3457E8]" : ""}`}
              />
              <span className="hidden sm:inline">Sync</span>
            </button>

            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="studio-btn-secondary rounded-full p-2 xl:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Sub-desktop Compact Pill Rail (lg screens) */}
        <div className="hidden border-t border-[#20231F]/15 bg-[#E9E7DF]/60 px-6 py-2 lg:block xl:hidden">
          <nav aria-label="Tablet Navigation" className="mx-auto flex max-w-[1440px] flex-wrap gap-1.5">
            {NAV_ITEMS.map((item) => {
              const isActive = item.id === activeRoute;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onSelectRoute(item.id)}
                  className={`inline-flex items-center gap-1.5 rounded-full border-[1.5px] border-[#20231F] px-3 py-1 text-xs font-semibold transition-colors ${
                    isActive
                      ? "bg-[#3457E8] text-[#FFFFFF]"
                      : "bg-[#FFFFFF] text-[#20231F] hover:bg-[#C7EF52]"
                  }`}
                >
                  <span className="font-mono text-[10px]">{item.code}</span>
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      {/* Live Deep Graphite Studio Telemetry Bar */}
      <div className="border-b-[1.5px] border-[#20231F] bg-[#20231F] text-[#F5F2EA]">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-x-6 gap-y-1.5 px-4 py-2 font-mono text-[11px] sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center gap-x-5 gap-y-1">
            <span className="inline-flex items-center gap-1.5">
              <span
                className={`h-2 w-2 rounded-full ${
                  error ? "bg-[#FF784F]" : "bg-[#C7EF52]"
                }`}
              />
              <span className="text-[#E9E7DF]/70">ENGINE:</span>
              <span className="font-semibold text-[#FFFFFF]">
                DUCKDB {health?.database.engine_version ?? "—"}
              </span>
            </span>
            <span>
              <span className="text-[#E9E7DF]/70">STANDARDIZED:</span>{" "}
              <span className="font-semibold text-[#C7EF52]">
                {(overview?.total_standardized_records ?? 0).toLocaleString()}
              </span>
            </span>
            <span>
              <span className="text-[#E9E7DF]/70">QUARANTINED:</span>{" "}
              <span className="font-semibold text-[#FF784F]">
                {(overview?.total_rejected_records ?? 0).toLocaleString()}
              </span>
            </span>
            <span className="hidden md:inline">
              <span className="text-[#E9E7DF]/70">PSEUDONYMS:</span>{" "}
              <span className="font-semibold text-[#FFFFFF]">HMAC-SHA256</span>
            </span>
          </div>
          <div className="flex items-center gap-4 text-[#E9E7DF]/80">
            <span>
              RUN:{" "}
              <span className="text-[#FFFFFF]">
                {quality?.run_id ?? "AWAITING_INGESTION"}
              </span>
            </span>
          </div>
        </div>
      </div>

      {/* Mobile Navigation Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex xl:hidden">
          <div
            className="fixed inset-0 bg-[#20231F]/45"
            onClick={() => setMobileMenuOpen(false)}
          />
          <div className="relative z-10 flex w-80 max-w-[85vw] flex-col justify-between border-r-[2px] border-[#20231F] bg-[#F5F2EA] p-5">
            <div>
              <div className="flex items-center justify-between border-b-[1.5px] border-[#20231F] pb-4">
                <div className="flex items-center gap-2.5">
                  <BrandMark className="h-8 w-8" />
                  <span className="text-base font-extrabold tracking-wide">SYNTERRA</span>
                </div>
                <button
                  type="button"
                  onClick={() => setMobileMenuOpen(false)}
                  className="rounded-lg border-[1.5px] border-[#20231F] bg-[#FFFFFF] p-1.5"
                  aria-label="Close navigation menu"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <nav className="mt-5 space-y-2" aria-label="Mobile Navigation">
                {NAV_ITEMS.map((item) => {
                  const isActive = item.id === activeRoute;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => {
                        onSelectRoute(item.id);
                        setMobileMenuOpen(false);
                      }}
                      className={`flex w-full items-center gap-3 rounded-xl border-[1.5px] border-[#20231F] px-3.5 py-2.5 text-left transition-colors ${
                        isActive
                          ? "bg-[#3457E8] text-[#FFFFFF] shadow-editorial-sm"
                          : "bg-[#FFFFFF] text-[#20231F] hover:bg-[#E9E7DF]"
                      }`}
                    >
                      <span
                        className={`font-mono text-xs font-semibold ${
                          isActive ? "text-[#C7EF52]" : "text-[#5A5D55]"
                        }`}
                      >
                        {item.code}
                      </span>
                      <div className="flex-1">
                        <p className="text-sm font-bold leading-tight">{item.label}</p>
                        <p
                          className={`text-[11px] ${
                            isActive ? "text-[#FFFFFF]/80" : "text-[#5A5D55]"
                          }`}
                        >
                          {item.subtitle}
                        </p>
                      </div>
                      {item.icon}
                    </button>
                  );
                })}
              </nav>
            </div>

            <div className="rounded-xl border-[1.5px] border-[#20231F] bg-[#20231F] p-3.5 font-mono text-xs text-[#F5F2EA]">
              <p className="text-[10px] uppercase tracking-wider text-[#C7EF52]">
                Runtime Status
              </p>
              <p className="mt-1">DuckDB {health?.database.engine_version ?? "—"}</p>
              <p className="text-[#E9E7DF]/70">
                Suppression: n &lt; {health?.privacy.min_cell_size ?? 10}
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Main Editorial Workspace */}
      <main className="mx-auto max-w-[1440px] px-4 py-8 sm:px-6 lg:px-8">
        {error && (
          <div
            role="alert"
            className="mb-6 flex flex-col justify-between gap-3 rounded-2xl border-[1.5px] border-[#20231F] bg-[#FF784F] px-5 py-4 text-[#20231F] shadow-editorial sm:flex-row sm:items-center"
          >
            <div>
              <p className="text-sm font-extrabold uppercase tracking-wide">
                Backend API Connection Interrupted
              </p>
              <p className="mt-0.5 text-xs font-medium">{error}</p>
            </div>
            <button
              type="button"
              onClick={onRefresh}
              className="studio-btn-secondary shrink-0 rounded-full px-4 py-1.5 text-xs font-bold"
            >
              Retry Connection
            </button>
          </div>
        )}

        <div key={activeRoute} className="studio-enter">
          {children}
        </div>
      </main>
    </div>
  );
};
