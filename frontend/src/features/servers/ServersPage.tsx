import { FileUp, Info, Plus, Server } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { PageHeader } from "@/components/layout/PageHeader";
import { useServers } from "@/api/queries";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { FirewallHelp } from "@/features/servers/FirewallHelp";
import { ServerCard } from "@/features/servers/ServerCard";
import { ImportDialog } from "@/features/servers/transfer/ImportDialog";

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
  const { items, running } = servers.data;
  const managed = items.filter((server) => server.status !== "stopped" && server.status !== "orphaned");
  return (
    <div className="space-y-6">
      {managed.length > 0 && (
        <Alert role="status">
          <Info className="text-primary" />
          <AlertTitle>Fermer MineControl arrête les serveurs</AlertTitle>
          <AlertDescription>
            {running === 1
              ? "Un serveur est en marche : en quittant MineControl, il est arrêté proprement, monde sauvegardé."
              : `${String(running)} serveurs sont en marche : en quittant MineControl, ils sont arrêtés proprement, monde sauvegardé.`}{" "}
            Gardez MineControl ouvert tant que vous jouez.
          </AlertDescription>
        </Alert>
      )}
      <div className="grid items-start gap-4 md:grid-cols-2 xl:grid-cols-3">
        {items.map((server) => (
          <ServerCard key={server.id} server={server} />
        ))}
      </div>
      <FirewallHelp servers={items} />
    </div>
  );
}

export function ServersPage() {
  const [importing, setImporting] = useState(false);
  return (
    <div className="space-y-6">
      <PageHeader
        title="Serveurs"
        description="Vos serveurs Minecraft locaux."
        actions={
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              aria-expanded={importing}
              onClick={() => {
                setImporting(true);
              }}
            >
              <FileUp />
              Importer un serveur
            </Button>
            <Button asChild>
              <Link to="/servers/new">
                <Plus />
                Nouveau serveur
              </Link>
            </Button>
          </div>
        }
      />
      {importing && (
        <ImportDialog
          onClose={() => {
            setImporting(false);
          }}
        />
      )}
      <ServerList />
    </div>
  );
}
