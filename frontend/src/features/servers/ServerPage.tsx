import { ArrowLeft, ServerOff } from "lucide-react";
import { lazy, Suspense, useState } from "react";
import { Link, Navigate, useParams, useSearchParams } from "react-router";

import { PageHeader } from "@/components/layout/PageHeader";
import { useServers, type ServerItem } from "@/api/queries";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ServerConsole } from "@/features/servers/console/ServerConsole";
import { ServerCard } from "@/features/servers/ServerCard";
import { FriendsCard } from "@/features/servers/friends/FriendsCard";
import { PregenCard } from "@/features/servers/PregenCard";
import { ServerMetricCharts, ServerMetricTiles } from "@/features/servers/monitoring/ServerMonitoring";
import { ServerLogo } from "@/features/servers/ServerLogo";
import { ServerStatusBadge } from "@/features/servers/ServerStatusBadge";
import { DiagnosticsPanel } from "@/features/servers/diagnostics/DiagnosticsPanel";
import { TAB_PARAM, isTab, tabsFor, type TabId } from "@/features/servers/serverTabs";
import { softwareLabel } from "@/lib/labels";

const FallenKingdomTab = lazy(async () => ({
  default: (await import("@/features/servers/fk/FallenKingdomTab")).FallenKingdomTab,
}));
const ServerPlugins = lazy(async () => ({
  default: (await import("@/features/servers/plugins/ServerPlugins")).ServerPlugins,
}));
const ServerDatapacks = lazy(async () => ({
  default: (await import("@/features/servers/datapacks/ServerDatapacks")).ServerDatapacks,
}));
const ServerFiles = lazy(async () => ({
  default: (await import("@/features/servers/files/ServerFiles")).ServerFiles,
}));
const ServerSettings = lazy(async () => ({
  default: (await import("@/features/servers/settings/ServerSettings")).ServerSettings,
}));
const ServerStats = lazy(async () => ({
  default: (await import("@/features/servers/stats/ServerStats")).ServerStats,
}));
const ServerPlayers = lazy(async () => ({
  default: (await import("@/features/servers/players/ServerPlayers")).ServerPlayers,
}));
const ServerBackups = lazy(async () => ({
  default: (await import("@/features/servers/backups/ServerBackups")).ServerBackups,
}));

/** The server's sections, one at a time; only the open one loads its data. */
function ServerTabs({ server }: { server: ServerItem }) {
  const [params, setParams] = useSearchParams();
  const requested = params.get(TAB_PARAM);
  const fallenKingdom = Boolean(server.fallen_kingdom);
  const tab: TabId = isTab(requested, server.software, fallenKingdom) ? requested : "console";
  return (
    <Tabs
      value={tab}
      onValueChange={(value) => {
        setParams(value === "console" ? {} : { [TAB_PARAM]: value }, { replace: true });
      }}
      className="min-w-0 gap-4"
    >
      {/* Every section stays in sight: the tabs wrap on a narrow screen. */}
      <TabsList
        aria-label="Sections du serveur"
        className="max-w-full flex-wrap justify-start group-data-[orientation=horizontal]/tabs:h-auto"
      >
        {tabsFor(server.software, fallenKingdom).map(({ id, label, icon: Icon }) => (
          <TabsTrigger key={id} value={id} className="px-3">
            <Icon aria-hidden />
            {label}
          </TabsTrigger>
        ))}
      </TabsList>
      {/* Kept mounted: the live console keeps its connection and scroll position. */}
      <TabsContent value="console" forceMount className="min-w-0 data-[state=inactive]:hidden">
        <ServerConsole server={server} />
      </TabsContent>
      <Suspense fallback={<Skeleton className="h-56 w-full" aria-label="Chargement" />}>
        {fallenKingdom && (
          <TabsContent value="fk" className="min-w-0">
            <FallenKingdomTab server={server} />
          </TabsContent>
        )}
        <TabsContent value="joueurs" className="min-w-0">
          <ServerPlayers server={server} />
        </TabsContent>
        <TabsContent value="statistiques" className="min-w-0">
          <ServerStats server={server} />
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
        <TabsContent value="mods" className="min-w-0">
          <ServerPlugins server={server} />
        </TabsContent>
        <TabsContent value="datapacks" className="min-w-0">
          <ServerDatapacks server={server} />
        </TabsContent>
        <TabsContent value="fichiers" className="min-w-0">
          <ServerFiles server={server} />
        </TabsContent>
        <TabsContent value="graphiques" className="min-w-0">
          <ServerMetricCharts serverId={server.id} />
        </TabsContent>
      </Suspense>
    </Tabs>
  );
}

const BACK = { to: "/servers", label: "Serveurs" };

function BackLink() {
  return (
    <Button asChild variant="ghost" size="sm" className="-ml-2">
      <Link to={BACK.to}>
        <ArrowLeft />
        {BACK.label}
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
      <PageHeader
        title={server.name}
        badge={<ServerStatusBadge server={server} />}
        icon={<ServerLogo server={server} className="size-11" />}
        description={`${softwareLabel(server)} ${server.minecraft_version} · port ${String(server.port)}`}
        back={BACK}
      />
      {/* Small screens: the state and its actions first, then the figures. */}
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="order-2 min-w-0 lg:order-none lg:col-span-2">
          <ServerMetricTiles serverId={server.id} />
        </div>
        <div className="order-3 min-w-0 space-y-4 lg:order-none">
          <DiagnosticsPanel key={`diagnostics-${server.id}`} server={server} />
          <ServerTabs key={server.id} server={server} />
        </div>
        <div className="order-1 space-y-4 lg:sticky lg:top-6 lg:order-none">
          <ServerCard server={server} linked={false} />
          <FriendsCard key={`friends-${server.id}`} server={server} />
          <PregenCard key={`pregen-${server.id}`} server={server} />
        </div>
      </div>
    </div>
  );
}
