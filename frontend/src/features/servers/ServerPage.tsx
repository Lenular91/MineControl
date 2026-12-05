import {
  Archive,
  ArrowLeft,
  FolderOpen,
  LineChart,
  Puzzle,
  ServerOff,
  SlidersHorizontal,
  SquareTerminal,
  Users,
  type LucideIcon,
} from "lucide-react";
import { useState } from "react";
import { Link, Navigate, useParams, useSearchParams } from "react-router";

import { useServers, type ServerItem } from "@/api/queries";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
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

const TAB_PARAM = "onglet";

const TABS = [
  { id: "console", label: "Console", icon: SquareTerminal },
  { id: "joueurs", label: "Joueurs", icon: Users },
  { id: "sauvegardes", label: "Sauvegardes", icon: Archive },
  { id: "reglages", label: "Réglages", icon: SlidersHorizontal },
  { id: "plugins", label: "Plugins", icon: Puzzle },
  { id: "fichiers", label: "Fichiers", icon: FolderOpen },
  { id: "graphiques", label: "Graphiques", icon: LineChart },
] as const satisfies readonly { id: string; label: string; icon: LucideIcon }[];

type TabId = (typeof TABS)[number]["id"];

function isTab(value: string | null): value is TabId {
  return TABS.some((tab) => tab.id === value);
}

/** The server's sections, one at a time; only the open one loads its data. */
function ServerTabs({ server }: { server: ServerItem }) {
  const [params, setParams] = useSearchParams();
  const requested = params.get(TAB_PARAM);
  const tab: TabId = isTab(requested) ? requested : "console";
  return (
    <Tabs
      value={tab}
      onValueChange={(value) => {
        setParams(value === "console" ? {} : { [TAB_PARAM]: value }, { replace: true });
      }}
      className="min-w-0 gap-4"
    >
      <div className="overflow-x-auto">
        <TabsList aria-label="Sections du serveur">
          {TABS.map(({ id, label, icon: Icon }) => (
            <TabsTrigger key={id} value={id} className="px-3">
              <Icon aria-hidden />
              {label}
            </TabsTrigger>
          ))}
        </TabsList>
      </div>
      {/* Kept mounted: the live console keeps its connection and scroll position. */}
      <TabsContent value="console" forceMount className="min-w-0 data-[state=inactive]:hidden">
        <ServerConsole server={server} />
      </TabsContent>
      <TabsContent value="joueurs" className="min-w-0">
        <ServerPlayers server={server} />
      </TabsContent>
      <TabsContent value="sauvegardes" className="min-w-0">
        <ServerBackups server={server} />
      </TabsContent>
      <TabsContent value="reglages" className="min-w-0">
        <ServerSettings server={server} />
      </TabsContent>
      <TabsContent value="plugins" className="min-w-0">
        <ServerPlugins server={server} />
      </TabsContent>
      <TabsContent value="fichiers" className="min-w-0">
        <ServerFiles server={server} />
      </TabsContent>
      <TabsContent value="graphiques" className="min-w-0">
        <ServerMetricCharts serverId={server.id} />
      </TabsContent>
    </Tabs>
  );
}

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
        <ServerTabs key={server.id} server={server} />
        <div className="order-first lg:sticky lg:top-6 lg:order-none">
          <ServerCard server={server} linked={false} />
        </div>
      </div>
    </div>
  );
}
