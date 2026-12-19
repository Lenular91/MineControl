import { ArrowUpRight, Cpu, MemoryStick, Play, Plus, Server, Star, Users } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";

import { useServerAction, useServers, type ServerItem } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { serverTotals, type ServerTotals } from "@/features/dashboard/serverTotals";
import { usePreferences } from "@/features/preferences/preferences";
import { byFavorite, byRecent, coverSource, entryFor, useLibrary } from "@/features/servers/library/library";
import { cn } from "@/lib/utils";
import { ServerLogo } from "@/features/servers/ServerLogo";
import { ServerStatusBadge } from "@/features/servers/ServerStatusBadge";
import { formatBytes, formatPercent } from "@/lib/format";

function Figure({ icon: Icon, label, value, note }: { icon: LucideIcon; label: string; value: string | null; note?: ReactNode }) {
  return (
    <div className="min-w-0 space-y-1">
      <dt className="flex items-center gap-1.5 text-xs text-muted-foreground">
        <Icon className="hidden size-3.5 text-primary @min-[18rem]/figures:block" aria-hidden />
        {label}
      </dt>
      <dd className="font-semibold tabular-nums @min-[18rem]/figures:text-xl">
        {value ?? (
          <>
            <span aria-hidden>—</span>
            <span className="sr-only">Non mesuré</span>
          </>
        )}
      </dd>
      {note && <dd className="text-xs text-muted-foreground">{note}</dd>}
    </div>
  );
}

function pendingNote(count: number) {
  return count > 0 ? `${String(count)} pas encore mesuré${count > 1 ? "s" : ""}.` : undefined;
}

function Figures({ totals }: { totals: ServerTotals }) {
  const hasPlayers = totals.playersUnknown < totals.active;
  const hasCpu = totals.cpuUnknown < totals.active;
  let playersNote: ReactNode;
  if (totals.playersUnknown > 0) {
    playersNote = `Inconnu pour ${String(totals.playersUnknown)} serveur${totals.playersUnknown > 1 ? "s" : ""}.`;
  } else if (totals.playersEstimated) {
    playersNote = (
      <Badge variant="outline" title="Compté d'après les messages de connexion de la console">
        estimé
      </Badge>
    );
  }
  return (
    <dl className="@container/figures grid grid-cols-3 gap-2 sm:gap-4">
      <Figure icon={Users} label="Joueurs" value={hasPlayers ? String(totals.players) : null} note={playersNote} />
      <Figure
        icon={Cpu}
        label="Processeur"
        value={hasCpu ? formatPercent(Math.round(totals.cpuPercent * 10) / 10) : null}
        note={pendingNote(totals.cpuUnknown)}
      />
      <Figure
        icon={MemoryStick}
        label="Mémoire"
        value={totals.measured > 0 ? formatBytes(totals.memoryBytes) : null}
        note={pendingNote(totals.active - totals.measured)}
      />
    </dl>
  );
}

function usage(server: ServerItem): string | null {
  const metrics = server.process?.metrics;
  if (!metrics) return null;
  const parts = [
    metrics.cpu_percent != null ? formatPercent(metrics.cpu_percent) : null,
    formatBytes(metrics.memory_bytes),
    metrics.players_online != null
      ? `${String(metrics.players_online)} joueur${metrics.players_online > 1 ? "s" : ""}`
      : null,
  ];
  return parts.filter((part) => part !== null).join(" · ");
}

// Only offer the shortcut when the snapshot explicitly rules out Internet access.
function canQuickStart(server: Partial<ServerItem>) {
  return server.status === "stopped" && server.install_state === "installed"
    && !!server.eula_accepted_at && server.open_to_friends === false
    && !server.crash_restart && !server.crash_restart_abandoned;
}

function QuickAccess({ server }: { server: ServerItem }) {
  const start = useServerAction();
  const canStart = canQuickStart(server);
  return (
    <div className="space-y-2">
      {server.open_to_friends && <p className="text-xs text-warning">Accès Internet demandé</p>}
      <div className="flex flex-wrap gap-2">
        {canStart && (
          <Button size="sm" disabled={start.isPending}
            onClick={() => { start.mutate({ serverId: server.id, action: "start" }); }}>
            <Play />Démarrer
          </Button>
        )}
        <Button size="sm" variant={canStart ? "outline" : "default"} asChild>
          <Link to={`/servers/${server.id}`}>Ouvrir <ArrowUpRight /></Link>
        </Button>
      </div>
      {start.isError && <ErrorState title="Démarrage impossible" error={start.error} />}
    </div>
  );
}

function Instances({ servers }: { servers: ServerItem[] }) {
  const library = useLibrary();
  const { prefs: { banner, theme, rememberVisits } } = usePreferences();
  const ordered = [...servers].sort(byFavorite(library));
  const recent = rememberVisits ? [...servers].sort(byRecent(library))[0] : undefined;
  const last = recent && entryFor(library, recent.id).visited ? recent : undefined;
  const first = ordered[0];
  const focus = last ?? (first && (ordered.length === 1 || entryFor(library, first.id).favorite) ? first : undefined);
  const items = focus ? [focus, ...ordered.filter(({ id }) => id !== focus.id)] : ordered;
  return (
    <ul className="space-y-2 border-t pt-3" aria-label="État des serveurs">
      {items.map((server) => {
        const { favorite, cover } = entryFor(library, server.id);
        const featured = server === focus;
        return (
          <li key={server.id} className={cn("min-w-0", featured
            ? "relative isolate space-y-3 overflow-hidden rounded-lg border bg-background p-3.5"
            : "py-1.5")}>
            {featured && (
              <>
                {banner && (
                  <img alt="" src={coverSource(cover, theme)} className={cn(
                    "absolute inset-y-0 right-0 -z-10 h-full w-[65%] object-cover opacity-60 [mask-image:linear-gradient(to_right,transparent,black_115%)]",
                    !cover?.startsWith("data:") && "[image-rendering:pixelated]",
                  )} />
                )}
                <p className="text-xs font-medium text-primary">
                  {last ? "Dernier serveur consulté" : favorite ? "Serveur favori" : "Accès rapide"}
                </p>
              </>
            )}
            <div className="flex flex-wrap items-center gap-2">
              <ServerLogo server={server} className="size-8" />
              <div className="min-w-0 flex-[1_1_6rem]">
                <div className="flex items-center gap-1.5">
                  <Link to={`/servers/${server.id}`} title={server.name}
                    className={cn("truncate font-medium hover:text-primary hover:underline underline-offset-4", !featured && "text-sm")}>
                    {server.name}
                  </Link>
                  {favorite && <Star aria-label="Favori" className="size-3.5 shrink-0 fill-current text-warning" />}
                </div>
                <p className="text-xs text-muted-foreground tabular-nums">
                  {usage(server) ?? `${server.minecraft_version} · port ${String(server.port)}`}
                </p>
              </div>
              <div className={cn("flex rounded-full", featured && "bg-card/95")}>
                <ServerStatusBadge server={server} />
              </div>
            </div>
            {featured && <QuickAccess server={server} />}
          </li>
        );
      })}
    </ul>
  );
}

/** The servers at a glance: what they use together, and the state of each. */
export function ServersCard() {
  const servers = useServers();

  let content: ReactNode;
  if (servers.isPending) {
    content = (
      <div className="space-y-3" aria-busy="true" aria-label="Chargement">
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-24 w-full" />
      </div>
    );
  } else if (!servers.data) {
    content = (
      <ErrorState title="Impossible de charger les serveurs" error={servers.error} onRetry={() => void servers.refetch()} />
    );
  } else if (servers.data.total === 0) {
    content = (
      <div className="space-y-3 text-sm text-muted-foreground">
        <p>Aucun serveur configuré</p>
        <Button asChild size="sm">
          <Link to="/servers/new">
            <Plus />
            Nouveau serveur
          </Link>
        </Button>
      </div>
    );
  } else {
    const { items, total, running } = servers.data;
    content = (
      <div className="space-y-5">
        <p className="text-sm text-muted-foreground">
          {String(running)} en cours d'exécution sur {String(total)}
        </p>
        <Figures totals={serverTotals(items)} />
        <Instances servers={items} />
      </div>
    );
  }

  return (
    <Card className="min-w-0 gap-4">
      <CardHeader className="flex flex-row items-center justify-between gap-2">
        <CardTitle className="flex items-center gap-2">
          <Server className="size-4 text-primary" aria-hidden />
          Serveurs
        </CardTitle>
        <Link to="/servers" className="text-sm text-primary underline-offset-4 hover:underline">
          Voir les serveurs
        </Link>
      </CardHeader>
      <CardContent>{content}</CardContent>
    </Card>
  );
}
