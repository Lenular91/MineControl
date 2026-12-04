import { PackageSearch, RefreshCw } from "lucide-react";
import { useState } from "react";
import { useSearchParams } from "react-router";

import { useCatalog, useRefreshCatalog } from "@/api/queries";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { DEFAULT_FILTERS, filterVersions, type VersionFilters } from "@/features/catalog/filters";
import { SourceAlerts } from "@/features/catalog/SourceAlerts";
import { VersionDetail } from "@/features/catalog/VersionDetail";
import { VersionFiltersBar } from "@/features/catalog/VersionFiltersBar";
import { VersionList } from "@/features/catalog/VersionList";
import { formatDateTime } from "@/lib/format";

const VERSION_PARAM = "version";

export function VersionsPage() {
  const catalog = useCatalog();
  const refresh = useRefreshCatalog();
  const [filters, setFilters] = useState<VersionFilters>(DEFAULT_FILTERS);
  const [params, setParams] = useSearchParams();
  const selectedId = params.get(VERSION_PARAM);

  const select = (versionId: string | null) => {
    setParams(versionId === null ? {} : { [VERSION_PARAM]: versionId });
  };

  let content: React.ReactNode;
  if (catalog.isPending) {
    content = (
      <div className="space-y-2" aria-busy="true" aria-label="Chargement">
        {Array.from({ length: 8 }, (_, index) => (
          <Skeleton key={index} className="h-10 w-full" />
        ))}
      </div>
    );
  } else if (!catalog.data) {
    content = (
      <ErrorState
        title="Impossible de charger le catalogue"
        error={catalog.error}
        onRetry={() => void catalog.refetch()}
      />
    );
  } else {
    const versions = filterVersions(catalog.data.versions, filters);
    content = (
      <div className="space-y-4">
        <SourceAlerts catalog={catalog.data} />
        <VersionFiltersBar filters={filters} paperKnown={catalog.data.paper.available} onChange={setFilters} />
        <div className="grid items-start gap-4 xl:grid-cols-[1fr_24rem]">
          <div className="min-w-0">
            {versions.length === 0 ? (
              <EmptyState icon={PackageSearch} title="Aucune version">
                Aucune version ne correspond à ces filtres.
              </EmptyState>
            ) : (
              <VersionList
                key={JSON.stringify(filters)}
                versions={versions}
                selectedId={selectedId}
                onSelect={select}
              />
            )}
          </div>
          {selectedId !== null && (
            <div className="min-w-0 xl:sticky xl:top-8">
              <VersionDetail versionId={selectedId} onClose={() => { select(null); }} />
            </div>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Versions Minecraft</h1>
          <p className="text-sm text-muted-foreground">
            Versions officielles disposant d'un serveur, et leur disponibilité pour Paper.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {catalog.data?.mojang.fetched_at && (
            <p className="text-xs text-muted-foreground">
              Liste du {formatDateTime(new Date(catalog.data.mojang.fetched_at))}
            </p>
          )}
          <Button
            variant="outline"
            size="sm"
            disabled={refresh.isPending || catalog.isPending}
            onClick={() => { refresh.mutate(); }}
          >
            <RefreshCw className={refresh.isPending ? "animate-spin" : undefined} />
            Actualiser
          </Button>
        </div>
      </div>
      {refresh.isError && (
        <ErrorState title="Actualisation impossible" error={refresh.error} />
      )}
      {content}
    </div>
  );
}
