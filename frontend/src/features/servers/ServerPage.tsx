import { ArrowLeft, ArrowDown, ServerOff } from "lucide-react";
import { lazy, Suspense, useEffect, useState } from "react";
import { Link, Navigate, useParams, useSearchParams } from "react-router";

import { useServers, type ServerItem } from "@/api/queries";
import { usePreferences } from "@/features/preferences/preferences";
import { editEntry } from "@/features/servers/library/library";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ServerConsole } from "@/features/servers/console/ServerConsole";
import { ServerHeader } from "@/features/servers/ServerHeader";
import { DiscordCard } from "@/features/servers/discord/DiscordCard";
import { FriendsCard } from "@/features/servers/friends/FriendsCard";
import { PregenCard } from "@/features/servers/PregenCard";
import { ServerMetricTiles } from "@/features/servers/monitoring/ServerMonitoring";
import { DiagnosticsPanel } from "@/features/servers/diagnostics/DiagnosticsPanel";
import { TAB_PARAM, tabFrom, tabsFor } from "@/features/servers/serverTabs";
import { cn } from "@/lib/utils";

const FallenKingdomTab = lazy(async () => ({
  default: (await import("@/features/servers/fk/FallenKingdomTab")).FallenKingdomTab,
}));
const EveningTab = lazy(async () => ({
  default: (await import("@/features/servers/minigames/EveningTab")).EveningTab,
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
const ServerWorlds = lazy(async () => ({
  default: (await import("@/features/servers/worlds/ServerWorlds")).ServerWorlds,
}));
const ServerBackups = lazy(async () => ({
  default: (await import("@/features/servers/backups/ServerBackups")).ServerBackups,
}));
const DiagnosticTab = lazy(async () => ({
  default: (await import("@/features/servers/vitals/DiagnosticTab")).DiagnosticTab,
}));

/** The server's sections, one at a time; only the open one loads its data. */
function ServerTabs({ server }: { server: ServerItem }) {
  const [params, setParams] = useSearchParams();
  const fallenKingdom = Boolean(server.fallen_kingdom);
  const purpose = { fallenKingdom, minigames: server.minigames };
  const tab = tabFrom(params, server.software, purpose);
  return (
    <Tabs
      value={tab}
      onValueChange={(value) => {
        setParams(value === "console" ? {} : { [TAB_PARAM]: value }, { replace: true });
      }}
      className="min-w-0 gap-5"
    >
      <TabsList
        id="sections-serveur"
        aria-label="Sections du serveur"
        variant="line"
        className={cn(
          "grid w-full scroll-mt-16 grid-cols-2 gap-1 border-b p-0 pb-1 group-data-[orientation=horizontal]/tabs:h-auto",
          fallenKingdom
            ? "@min-[36rem]/server:grid-cols-4 @min-[71rem]/server:flex"
            : server.minigames
            ? "@min-[36rem]/server:grid-cols-4 @min-[68rem]/server:flex"
            : "@min-[36rem]/server:grid-cols-5 @min-[64rem]/server:flex",
        )}
      >
        {tabsFor(server.software, purpose).map(({ id, label, icon: Icon }) => (
          <TabsTrigger
            key={id}
            value={id}
            className="h-auto min-h-10 flex-auto gap-2 px-1.5 py-2 text-xs text-muted-foreground after:bg-primary hover:bg-muted/60 data-[state=active]:text-primary dark:data-[state=active]:text-primary @min-[25rem]/server:text-sm @min-[72rem]/server:px-3"
          >
            <Icon className="hidden @min-[25rem]/server:block" aria-hidden />
            <span className="whitespace-normal">{label}</span>
          </TabsTrigger>
        ))}
      </TabsList>
      <div className="grid min-w-0 items-start gap-5 @min-[59rem]/server:grid-cols-[minmax(0,1fr)_20rem] @min-[76rem]/server:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="min-w-0">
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
            {server.minigames && (
              <TabsContent value="soiree" className="min-w-0">
                <EveningTab server={server} />
              </TabsContent>
            )}
            <TabsContent value="joueurs" className="min-w-0">
              <ServerPlayers server={server} />
            </TabsContent>
            <TabsContent value="statistiques" className="min-w-0">
              <ServerStats server={server} />
            </TabsContent>
            <TabsContent value="mondes" className="min-w-0">
              <ServerWorlds key={server.id} server={server} />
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
            <TabsContent value="diagnostic" className="min-w-0">
              <DiagnosticTab key={server.id} server={server} />
            </TabsContent>
          </Suspense>
        </div>
        <aside id="outils-serveur" tabIndex={-1} aria-label="Outils du serveur" className="grid min-w-0 scroll-mt-16 items-start gap-4 @min-[41rem]/server:grid-cols-2 @min-[59rem]/server:grid-cols-1">
          <FriendsCard server={server} />
          <DiscordCard server={server} />
          <PregenCard server={server} />
        </aside>
      </div>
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

/** One server, with shared controls above the active section. */
export function ServerPage() {
  const { serverId = "" } = useParams();
  const servers = useServers();
  const server = servers.data?.items.find((item) => item.id === serverId);
  const [seen, setSeen] = useState(false); // shown once: gone later means deleted from here
  if (server && !seen) setSeen(true);
  const { prefs: { rememberVisits } } = usePreferences();
  const visitedId = rememberVisits ? server?.id : undefined;
  useEffect(() => {
    if (visitedId) editEntry(visitedId, { visited: Date.now() });
  }, [visitedId]);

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
    <div data-server-page="" className="@container/server min-w-0 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-1">
        <BackLink />
        <Button asChild size="sm" variant="ghost" className="text-muted-foreground @min-[59rem]/server:hidden">
          <a href="#outils-serveur">
            {server.open_to_friends ? <span className="text-warning">Accès Internet demandé</span> : "Accès et monde"}
            <ArrowDown />
          </a>
        </Button>
      </div>
      <ServerHeader key={server.id} server={server} />
      <ServerMetricTiles key={`metrics-${server.id}`} serverId={server.id} />
      <DiagnosticsPanel key={`diagnostics-${server.id}`} server={server} />
      <ServerTabs key={`tabs-${server.id}`} server={server} />
    </div>
  );
}
