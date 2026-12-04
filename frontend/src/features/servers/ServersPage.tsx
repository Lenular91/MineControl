import { Server } from "lucide-react";

import { useServers } from "@/api/queries";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Skeleton } from "@/components/ui/skeleton";
import { ServerCard } from "@/features/servers/ServerCard";

function ServerList() {
  const servers = useServers();

  if (servers.isPending) {
    return (
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3" aria-busy="true" aria-label="Chargement">
        <Skeleton className="h-56" />
        <Skeleton className="h-56" />
        <Skeleton className="h-56" />
      </div>
    );
  }
  if (!servers.data) {
    return (
      <ErrorState
        title="Impossible de charger les serveurs"
        error={servers.error}
        onRetry={() => void servers.refetch()}
      />
    );
  }
  if (servers.data.items.length === 0) {
    return (
      <EmptyState icon={Server} title="Aucun serveur">
        La création de serveurs arrivera avec le catalogue des versions Minecraft et l'installation de Java.
      </EmptyState>
    );
  }
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {servers.data.items.map((server) => (
        <ServerCard key={server.id} server={server} />
      ))}
    </div>
  );
}

export function ServersPage() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Serveurs</h1>
        <p className="text-sm text-muted-foreground">Vos serveurs Minecraft locaux.</p>
      </div>
      <ServerList />
    </div>
  );
}
