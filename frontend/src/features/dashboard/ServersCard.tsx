import { Cpu, MemoryStick, Plus, Server, Users } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";

import { useServers, type ServerItem } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { serverTotals, type ServerTotals } from "@/features/dashboard/serverTotals";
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

function Instances({ servers }: { servers: ServerItem[] }) {
  return (
    <ul className="divide-y border-t pt-3" aria-label="État des serveurs">
      {servers.map((server) => (
        <li key={server.id} className="flex items-center gap-3 py-2.5 first:pt-0 last:pb-0">
          <ServerLogo server={server} className="size-8" />
          <div className="min-w-0 flex-1">
            <Link
              to={`/servers/${server.id}`}
              className="block truncate text-sm font-medium hover:text-primary hover:underline underline-offset-4"
              title={server.name}
            >
              {server.name}
            </Link>
            <p className="truncate text-xs text-muted-foreground tabular-nums">
              {usage(server) ?? `${server.minecraft_version} · port ${String(server.port)}`}
            </p>
          </div>
          <ServerStatusBadge server={server} />
        </li>
      ))}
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
