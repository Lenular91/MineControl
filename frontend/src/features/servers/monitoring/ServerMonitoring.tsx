import { lazy, Suspense } from "react";

import { useServerMetrics, type ServerMetrics } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Skeleton } from "@/components/ui/skeleton";
import { MetricTiles } from "@/features/servers/monitoring/MetricTiles";

// Recharts is the largest dependency: load it with the charts only.
const MetricCharts = lazy(() =>
  import("@/features/servers/monitoring/MetricCharts").then((module) => ({
    default: module.MetricCharts,
  })),
);

function useMetrics(serverId: string): { metrics: ServerMetrics | undefined; failure: React.ReactNode } {
  const query = useServerMetrics(serverId);
  const failure =
    !query.data && query.isError ? (
      <ErrorState
        title="Impossible de charger les mesures"
        error={query.error}
        onRetry={() => void query.refetch()}
      />
    ) : null;
  return { metrics: query.data, failure };
}

/** The last measure of a server, one tile per figure. */
export function ServerMetricTiles({ serverId }: { serverId: string }) {
  const { metrics, failure } = useMetrics(serverId);
  if (failure) return failure;
  if (!metrics) return <Skeleton className="h-16" aria-busy="true" aria-label="Chargement des mesures" />;
  if (metrics.status === "stopped") return null;
  return <MetricTiles metrics={metrics} />;
}

/** The last hour of a server, as charts (same query: no extra request). */
export function ServerMetricCharts({ serverId }: { serverId: string }) {
  const { metrics } = useMetrics(serverId);
  if (!metrics) return null; // the tiles show the loading and error states
  return (
    <Suspense fallback={<Skeleton className="h-56" />}>
      {metrics.status === "stopped" && (
        <div role="group" aria-label="Mesures du serveur" className="mb-4 flex flex-wrap gap-x-3 text-sm text-muted-foreground">
          <span>Serveur arrêté.</span>
          <span>TPS · <span>Non mesuré</span></span>
        </div>
      )}
      <MetricCharts metrics={metrics} />
    </Suspense>
  );
}
