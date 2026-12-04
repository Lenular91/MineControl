import { Plus, Server } from "lucide-react";
import { Link } from "react-router";

import { useServers } from "@/api/queries";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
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
        Créez votre premier serveur : choisissez une version de Minecraft, réglez-le, et MineControl
        l'installe pour vous.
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
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Serveurs</h1>
          <p className="text-sm text-muted-foreground">Vos serveurs Minecraft locaux.</p>
        </div>
        <Button asChild>
          <Link to="/servers/new">
            <Plus />
            Nouveau serveur
          </Link>
        </Button>
      </div>
      <ServerList />
    </div>
  );
}
