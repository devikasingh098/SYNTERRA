import { useState } from "react";
import { useSystemStatus } from "./hooks/useSystemStatus";
import { AppShell } from "./layouts/AppShell";
import type { NavigationRoute } from "./lib/types";
import { IngestionPage } from "./pages/IngestionPage";
import { OverviewPage } from "./pages/OverviewPage";
import { PrivacyPage } from "./pages/PrivacyPage";
import { QualityPage } from "./pages/QualityPage";
import { QueryPage } from "./pages/QueryPage";
import { ValidationPage } from "./pages/ValidationPage";

export function App() {
  const [activeRoute, setActiveRoute] = useState<NavigationRoute>("overview");
  const { health, overview, quality, privacy, research, loading, error, refresh } =
    useSystemStatus();

  const renderPage = () => {
    switch (activeRoute) {
      case "overview":
        return (
          <OverviewPage
            health={health}
            overview={overview}
            quality={quality}
            privacy={privacy}
            research={research}
            loading={loading}
            onNavigate={setActiveRoute}
          />
        );
      case "ingestion":
        return (
          <IngestionPage
            overview={overview}
            quality={quality}
            onIngestionComplete={refresh}
          />
        );
      case "quality":
        return <QualityPage quality={quality} />;
      case "privacy":
        return <PrivacyPage health={health} privacy={privacy} />;
      case "query":
        return <QueryPage research={research} />;
      case "validation":
        return <ValidationPage />;
      default:
        return (
          <OverviewPage
            health={health}
            overview={overview}
            quality={quality}
            privacy={privacy}
            research={research}
            loading={loading}
            onNavigate={setActiveRoute}
          />
        );
    }
  };

  return (
    <AppShell
      activeRoute={activeRoute}
      onSelectRoute={setActiveRoute}
      health={health}
      overview={overview}
      quality={quality}
      loading={loading}
      error={error}
      onRefresh={refresh}
    >
      {renderPage()}
    </AppShell>
  );
}

export default App;
