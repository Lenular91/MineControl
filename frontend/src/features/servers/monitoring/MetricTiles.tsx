import { Cpu, Gauge, MemoryStick, Timer, Users } from "lucide-react";

import type { ServerMetrics } from "@/api/queries";
import { Badge } from "@/components/ui/badge";
import { ResourceCard } from "@/features/dashboard/ResourceCard";
import { formatBytes, formatDuration, formatPercent } from "@/lib/format";

const NOT_RUNNING = "—";

function PlayersDetail({ metrics }: { metrics: ServerMetrics }) {
  const players = metrics.players;
  if (!players) {
    if (metrics.live) return "Inconnu : ce serveur n'a ni MSMP ni console suivie.";
    return metrics.status === "stopped" ? "Serveur arrêté." : "Première mesure dans quelques secondes.";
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
  const waiting = metrics.status === "stopped" ? "Serveur arrêté." : "Première mesure dans quelques secondes.";
  const memoryPercent = last ? (last.memory_bytes / metrics.memory_max_bytes) * 100 : undefined;

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5" aria-label="Mesures du serveur" role="group">
      <ResourceCard
        title="Processeur"
        icon={Cpu}
        value={last?.cpu_percent != null ? formatPercent(last.cpu_percent) : NOT_RUNNING}
        percent={last?.cpu_percent ?? undefined}
        detail={last ? "Part de toute la machine." : waiting}
      />
      <ResourceCard
        title="Mémoire"
        icon={MemoryStick}
        value={last ? formatBytes(last.memory_bytes) : NOT_RUNNING}
        percent={memoryPercent === undefined ? undefined : Math.min(memoryPercent, 100)}
        detail={
          last
            ? `Maximum de Java (tas) : ${formatBytes(metrics.memory_max_bytes)}`
            : waiting
        }
      />
      <ResourceCard
        title="Joueurs"
        icon={Users}
        value={
          metrics.players
            ? `${String(metrics.players.online)} / ${String(metrics.max_players)}`
            : NOT_RUNNING
        }
        detail={<PlayersDetail metrics={metrics} />}
      />
      <ResourceCard
        title="Durée de fonctionnement"
        icon={Timer}
        value={metrics.uptime_seconds != null ? formatDuration(metrics.uptime_seconds) : NOT_RUNNING}
        detail={metrics.uptime_seconds != null ? "Depuis le lancement de Java." : "Serveur arrêté."}
      />
      <ResourceCard
        title="TPS"
        icon={Gauge}
        value={<span className="text-base text-muted-foreground">Non disponible</span>}
        detail="Pas encore mesuré par MineControl."
      />
    </div>
  );
}
