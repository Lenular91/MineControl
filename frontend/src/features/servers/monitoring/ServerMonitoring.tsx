import { lazy, Suspense } from "react";

import { useServerMetrics, type ServerMetrics } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Skeleton } from "@/components/ui/skeleton";
import { ResourceCardSkeleton } from "@/features/dashboard/ResourceCard";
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
  if (!metrics) {
    return (
      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-5 [&>*:last-child]:col-span-2 xl:[&>*:last-child]:col-span-1" aria-busy="true" aria-label="Chargement des mesures">
        {Array.from({ length: 5 }, (_, index) => (
          <ResourceCardSkeleton key={index} />
        ))}
      </div>
    );
  }
  return <MetricTiles metrics={metrics} />;
}

/** The last hour of a server, as charts (same query: no extra request). */
export function ServerMetricCharts({ serverId }: { serverId: string }) {
  const { metrics } = useMetrics(serverId);
  if (!metrics) return null; // the tiles show the loading and error states
  return (
    <Suspense fallback={<Skeleton className="h-56" />}>
      <MetricCharts metrics={metrics} />
    </Suspense>
  );
}
