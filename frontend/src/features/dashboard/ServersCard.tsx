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
import {
  serverTotals,
  type ServerTotals,
} from "@/features/dashboard/serverTotals";
import { ServerBlock } from "@/features/servers/ServerBlock";
import { ServerStatusBadge } from "@/features/servers/ServerStatusBadge";
import { formatBytes, formatPercent } from "@/lib/format";

function Figure({
  icon: Icon,
  label,
  value,
  note,
}: {
  icon: LucideIcon;
  label: string;
  value: string;
  note?: ReactNode;
}) {
  return (
    <div className="min-w-0 space-y-1">
      <dt className="flex items-center gap-1.5 text-xs text-muted-foreground">
        <Icon className="size-3.5 text-primary" aria-hidden />
        {label}
      </dt>
      <dd className="text-xl font-semibold tabular-nums">{value}</dd>
      {note && <dd className="text-xs text-muted-foreground">{note}</dd>}
    </div>
  );
}

function Figures({ totals }: { totals: ServerTotals }) {
  const idle = totals.active === 0;
  const unmeasured = totals.active - totals.measured;
  const measureNote = idle
    ? "Aucun serveur en marche."
    : unmeasured > 0
      ? `${String(unmeasured)} pas encore mesuré${unmeasured > 1 ? "s" : ""}.`
      : undefined;
  let playersNote: ReactNode = measureNote;
  if (!idle && totals.playersUnknown > 0) {
    playersNote = `Inconnu pour ${String(totals.playersUnknown)} serveur${totals.playersUnknown > 1 ? "s" : ""}.`;
  } else if (totals.playersEstimated) {
    playersNote = (
      <Badge
        variant="outline"
        title="Compté d'après les messages de connexion de la console"
      >
        estimé
      </Badge>
    );
  }
  return (
    <dl className="grid grid-cols-3 gap-4">
      <Figure
        icon={Users}
        label="Joueurs"
        value={idle ? "—" : String(totals.players)}
        note={playersNote}
      />
      <Figure
        icon={Cpu}
        label="Processeur"
        value={
          idle ? "—" : formatPercent(Math.round(totals.cpuPercent * 10) / 10)
        }
        note={measureNote}
      />
      <Figure
        icon={MemoryStick}
        label="Mémoire"
        value={idle ? "—" : formatBytes(totals.memoryBytes)}
        note={measureNote}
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
    <ul className="divide-y" aria-label="État des serveurs">
      {servers.map((server) => (
        <li
          key={server.id}
          className="flex items-center gap-3 py-2.5 first:pt-0 last:pb-0"
        >
          <ServerBlock server={server} className="size-6" />
          <div className="min-w-0 flex-1">
            <Link
              to={`/servers/${server.id}`}
              className="block truncate text-sm font-medium hover:text-primary hover:underline underline-offset-4"
              title={server.name}
            >
              {server.name}
            </Link>
            <p className="truncate text-xs text-muted-foreground tabular-nums">
              {usage(server) ??
                `${server.minecraft_version} · port ${String(server.port)}`}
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
      <ErrorState
        title="Impossible de charger les serveurs"
        error={servers.error}
        onRetry={() => void servers.refetch()}
      />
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
    <Card className="min-w-0">
      <CardHeader className="flex flex-row items-center justify-between gap-2">
        <CardTitle className="flex items-center gap-2">
          <Server className="size-4 text-primary" aria-hidden />
          Serveurs
        </CardTitle>
        <Link
          to="/servers"
          className="text-sm text-primary underline-offset-4 hover:underline"
        >
          Voir les serveurs
        </Link>
      </CardHeader>
      <CardContent>{content}</CardContent>
    </Card>
  );
}
