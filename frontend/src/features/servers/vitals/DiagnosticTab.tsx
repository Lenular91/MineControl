import { lazy, Suspense, useState } from "react";

import { useVitals, useVitalsChecks, type ServerItem } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Skeleton } from "@/components/ui/skeleton";
import { ServerMetricCharts } from "@/features/servers/monitoring/ServerMonitoring";

import { AdvancedVitals } from "./AdvancedVitals";
import { AnomaliesList } from "./AnomaliesList";
import { HeapCard } from "./HeapCard";
import { InstalledCard } from "./InstalledCard";
import { MinigamesFilesCard } from "./MinigamesFilesCard";
import { PaceCard } from "./PaceCard";
import { SlowdownsCard } from "./SlowdownsCard";
import { VitalsSettingsForm } from "./VitalsSettingsForm";

// Recharts is the largest dependency: load it with the charts only.
const PaceCharts = lazy(async () => ({ default: (await import("./PaceCharts")).PaceCharts }));

/** How the server feels, what is wrong, and what is installed on it (ADR 0104). */
export function DiagnosticTab({ server }: { server: ServerItem }) {
  const vitals = useVitals(server.id);
  const checks = useVitalsChecks(server);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const view = vitals.data;
  const measured = view?.samples.filter((sample) => sample.tps !== null).length ?? 0;
  return (
    <div className="@container/diagnostic min-w-0 space-y-5">
      {view ? (
        <PaceCard vitals={view} settingsOpen={settingsOpen} onSettings={() => { setSettingsOpen(!settingsOpen); }}>
          {settingsOpen && (
            <VitalsSettingsForm serverId={server.id} settings={view.settings} onDone={() => { setSettingsOpen(false); }} />
          )}
        </PaceCard>
      ) : vitals.isPending ? (
        <Skeleton className="h-44" aria-busy="true" aria-label="Chargement du diagnostic" />
      ) : (
        <ErrorState title="Impossible de charger le diagnostic" error={vitals.error} onRetry={() => void vitals.refetch()} />
      )}
      {checks.data ? (
        <AnomaliesList anomalies={checks.data.anomalies} />
      ) : checks.isPending ? (
        <Skeleton className="h-6 w-56" aria-busy="true" aria-label="Recherche des anomalies" />
      ) : (
        <ErrorState title="Impossible de chercher les anomalies" error={checks.error} onRetry={() => void checks.refetch()} />
      )}
      {view && (
        <div className="grid items-start gap-4 @min-[44rem]/diagnostic:grid-cols-2">
          <HeapCard vitals={view} />
          <SlowdownsCard vitals={view} />
        </div>
      )}
      <div className="space-y-4">
        <ServerMetricCharts serverId={server.id} />
        {view && measured > 1 && (
          <Suspense fallback={<Skeleton className="h-56" />}>
            <PaceCharts vitals={view} />
          </Suspense>
        )}
      </div>
      {view && <AdvancedVitals vitals={view} minigames={server.minigames} />}
      <div className="grid items-start gap-4 @min-[44rem]/diagnostic:grid-cols-2">
        {checks.data && <InstalledCard server={server} checks={checks.data} />}
        {server.minigames && <MinigamesFilesCard server={server} />}
      </div>
    </div>
  );
}
