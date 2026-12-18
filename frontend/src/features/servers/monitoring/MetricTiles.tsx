import { Cpu, MemoryStick, Timer, Users } from "lucide-react";

import type { ServerMetrics } from "@/api/queries";
import { Badge } from "@/components/ui/badge";
import { ResourceCard } from "@/features/dashboard/ResourceCard";
import { ServerFold } from "@/features/servers/ServerFold";
import { TpsTile } from "@/features/servers/monitoring/TpsTile";
import { formatBytes, formatDuration, formatPercent } from "@/lib/format";

const UNAVAILABLE = "—";

function PlayersDetail({ metrics }: { metrics: ServerMetrics }) {
  const players = metrics.players;
  if (!players) {
    if (metrics.live) return "Inconnu : ce serveur n'a ni MSMP ni console suivie.";
    return "Première mesure dans quelques secondes.";
  }
  return (
    <span className="flex min-w-0 flex-wrap items-center gap-1.5">
      {players.source === "console" && (
        <Badge variant="outline" title="Compté d'après les messages de connexion de la console">
          estimé
        </Badge>
      )}
      <span className="truncate" title={players.names.join(", ")}>
        {players.names.length > 0 ? players.names.join(", ") : "Personne n'est connecté."}
      </span>
    </span>
  );
}

/** The last measure of a server: one tile per figure, nothing invented when stopped. */
export function MetricTiles({ metrics }: { metrics: ServerMetrics }) {
  const last = metrics.live ? metrics.samples.at(-1) : undefined;
  const waiting = "En attente de mesure.";

  const cpu = last?.cpu_percent != null ? formatPercent(last.cpu_percent) : UNAVAILABLE;
  const memory = last ? formatBytes(last.memory_bytes) : UNAVAILABLE;
  const players = metrics.players ? `${String(metrics.players.online)} / ${String(metrics.max_players)}` : UNAVAILABLE;
  const summary = (
    <span className="flex flex-1 flex-wrap items-center justify-between gap-2 text-xs tabular-nums">
      <span className="flex items-center gap-1.5">
        <Cpu aria-hidden className="size-4 text-primary" /><span className="sr-only">Processeur</span>{cpu}
      </span>
      <span className="flex items-center gap-1.5">
        <MemoryStick aria-hidden className="size-4 text-primary" /><span className="sr-only">Mémoire</span>{memory}
      </span>
      <span className="flex items-center gap-1.5">
        <Users aria-hidden className="size-4 text-primary" /><span className="sr-only">Joueurs</span>{players}
        {metrics.players?.source === "console" && " (estimé)"}
      </span>
    </span>
  );

  return (
    <div role="group" aria-label="Mesures du serveur" className="overflow-hidden rounded-xl border bg-card">
      <ServerFold summary={summary}>
        <div className="grid grid-cols-2 gap-px bg-border @min-[54rem]/server:grid-cols-[1fr_1.25fr_1fr_1fr_1.25fr] [&>*:last-child]:col-span-2 @min-[54rem]/server:[&>*:last-child]:col-span-1">
          <ResourceCard
            grouped
            title="Processeur"
            icon={Cpu}
            value={cpu}
            percent={last?.cpu_percent ?? undefined}
            detail={last?.cpu_percent != null ? "Part de toute la machine." : waiting}
          />
          <ResourceCard
            grouped
            title="Mémoire"
            icon={MemoryStick}
            value={memory}
            detail={
              last
                ? `Mémoire du processus. Plafond du tas Java uniquement · ${formatBytes(metrics.memory_max_bytes)}`
                : waiting
            }
          />
          <ResourceCard
            grouped
            title="Joueurs"
            icon={Users}
            value={players}
            detail={<PlayersDetail metrics={metrics} />}
          />
          <ResourceCard
            grouped
            title="Durée"
            icon={Timer}
            value={metrics.uptime_seconds != null ? formatDuration(metrics.uptime_seconds) : UNAVAILABLE}
            detail={metrics.uptime_seconds != null ? "Depuis le lancement de Java." : waiting}
          />
          <TpsTile metrics={metrics} />
        </div>
      </ServerFold>
    </div>
  );
}
