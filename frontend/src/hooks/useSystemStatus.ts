import { useCallback, useEffect, useState } from "react";
import {
  getApiHealth,
  getPrivacyReport,
  getQualityReport,
  getResearchSummary,
  getSystemOverview,
} from "../lib/api";
import type {
  HealthResponse,
  PrivacyReportResponse,
  QualityReportResponse,
  ResearchSummaryResponse,
  SystemOverviewResponse,
} from "../lib/types";

export interface SystemStatusState {
  health: HealthResponse | null;
  overview: SystemOverviewResponse | null;
  quality: QualityReportResponse | null;
  privacy: PrivacyReportResponse | null;
  research: ResearchSummaryResponse | null;
  loading: boolean;
  error: string | null;
  lastCheckedAt: string | null;
  refresh: () => void;
}

export function useSystemStatus(): SystemStatusState {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [overview, setOverview] = useState<SystemOverviewResponse | null>(null);
  const [quality, setQuality] = useState<QualityReportResponse | null>(null);
  const [privacy, setPrivacy] = useState<PrivacyReportResponse | null>(null);
  const [research, setResearch] = useState<ResearchSummaryResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [lastCheckedAt, setLastCheckedAt] = useState<string | null>(null);
  const [reloadNonce, setReloadNonce] = useState<number>(0);

  const refresh = useCallback(() => {
    setReloadNonce((prev) => prev + 1);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    Promise.all([
      getApiHealth(controller.signal),
      getSystemOverview(controller.signal),
      getQualityReport(controller.signal),
      getPrivacyReport(controller.signal),
      getResearchSummary(controller.signal),
    ])
      .then(([healthData, overviewData, qualityData, privacyData, researchData]) => {
        setHealth(healthData);
        setOverview(overviewData);
        setQuality(qualityData);
        setPrivacy(privacyData);
        setResearch(researchData);
        setLastCheckedAt(new Date().toISOString());
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        const message =
          err instanceof Error
            ? err.message
            : "Failed to connect to SYNTERRA backend.";
        setError(message);
        setHealth(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [reloadNonce]);

  return {
    health,
    overview,
    quality,
    privacy,
    research,
    loading,
    error,
    lastCheckedAt,
    refresh,
  };
}
