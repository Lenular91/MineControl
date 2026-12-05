import { ArrowLeft, ServerOff } from "lucide-react";
import { useState } from "react";
import { Link, Navigate, useParams } from "react-router";

import { useServers } from "@/api/queries";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ServerConsole } from "@/features/servers/console/ServerConsole";
import { ServerCard } from "@/features/servers/ServerCard";
import { ServerMetricCharts, ServerMetricTiles } from "@/features/servers/monitoring/ServerMonitoring";
import { ServerPlayers } from "@/features/servers/players/ServerPlayers";
import { ServerPlugins } from "@/features/servers/plugins/ServerPlugins";
import { ServerBackups } from "@/features/servers/backups/ServerBackups";
import { ServerFiles } from "@/features/servers/files/ServerFiles";
import { ServerSettings } from "@/features/servers/settings/ServerSettings";
import { ServerStatusBadge } from "@/features/servers/ServerStatusBadge";
import { SOFTWARE_LABELS } from "@/lib/labels";

function BackLink() {
  return (
    <Button asChild variant="ghost" size="sm" className="-ml-2">
      <Link to="/servers">
        <ArrowLeft />
        Serveurs
      </Link>
    </Button>
  );
}

/** One server: its live console, with its details and actions beside it. */
export function ServerPage() {
  const { serverId = "" } = useParams();
  const servers = useServers();
  const server = servers.data?.items.find((item) => item.id === serverId);
  const [seen, setSeen] = useState(false); // shown once: gone later means deleted from here
  if (server && !seen) setSeen(true);

  if (servers.isPending) {
    return (
      <div className="space-y-6" aria-busy="true" aria-label="Chargement">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-[60vh]" />
      </div>
    );
  }
  if (!servers.data) {
    return (
      <ErrorState
        title="Impossible de charger le serveur"
        error={servers.error}
        onRetry={() => void servers.refetch()}
      />
    );
  }
  if (!server) {
    if (seen) return <Navigate to="/servers" replace />; // deleted from this page
    return (
      <div className="space-y-6">
        <BackLink />
        <EmptyState icon={ServerOff} title="Serveur introuvable">
          Ce serveur n'existe pas ou a été supprimé.
        </EmptyState>
      </div>
    );
  }
  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <BackLink />
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="min-w-0 truncate text-2xl font-semibold tracking-tight" title={server.name}>
            {server.name}
          </h1>
          <ServerStatusBadge server={server} />
        </div>
        <p className="text-sm text-muted-foreground">
          {SOFTWARE_LABELS[server.software]} {server.minecraft_version} · port {server.port}
        </p>
      </div>
      <ServerMetricTiles serverId={server.id} />
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <ServerConsole key={server.id} server={server} />
        <ServerCard server={server} linked={false} />
      </div>
      <ServerPlayers key={`players-${server.id}`} server={server} />
      <ServerBackups key={`backups-${server.id}`} server={server} />
      <ServerSettings key={`settings-${server.id}`} server={server} />
      <ServerPlugins key={`plugins-${server.id}`} server={server} />
      <ServerFiles key={`files-${server.id}`} server={server} />
      <ServerMetricCharts serverId={server.id} />
    </div>
  );
}
