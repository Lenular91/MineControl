import { CalendarClock, Clock, Trophy } from "lucide-react";
import { useSearchParams } from "react-router";

import { useServerStats, type ServerItem, type StatsPeriod } from "@/api/queries";
import { EmptyState } from "@/components/states/EmptyState";
import { ErrorState } from "@/components/states/ErrorState";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { PlayerStats } from "@/features/servers/stats/PlayerStats";
import { StatsRecords } from "@/features/servers/stats/StatsRecords";
import { StatsTable } from "@/features/servers/stats/StatsTable";
import { PERIODS } from "@/features/servers/stats/statFormat";
import { formatDateTime } from "@/lib/format";

const PERIOD_PARAM = "periode";
const PLAYER_PARAM = "joueur";

function PeriodPicker({ period, onChange }: { period: StatsPeriod; onChange: (period: StatsPeriod) => void }) {
  return (
    <div role="group" aria-label="Période" className="inline-flex rounded-lg border bg-card p-1">
      {PERIODS.map((item) => (
        <Button
          key={item.id}
          type="button"
          size="sm"
          variant={item.id === period ? "secondary" : "ghost"}
          aria-pressed={item.id === period}
          onClick={() => {
            onChange(item.id);
          }}
        >
          {item.label}
        </Button>
      ))}
    </div>
  );
}

function Overview({ server, period, onOpen }: { server: ServerItem; period: StatsPeriod; onOpen: (uuid: string) => void }) {
  const stats = useServerStats(server, period);
  if (stats.isPending) {
    return (
      <div className="space-y-3" aria-busy="true" aria-label="Chargement">
        <Skeleton className="h-24" />
        <Skeleton className="h-48" />
      </div>
    );
  }
  if (stats.isError) {
    return <ErrorState title="Statistiques indisponibles" error={stats.error} onRetry={() => void stats.refetch()} />;
  }
  const data = stats.data;
  if (data.reason === "version_too_old") {
    return (
      <EmptyState icon={Clock} title="Pas de statistiques pour cette version">
        Cette version de Minecraft (avant 1.7.2) n'enregistre pas de statistiques.
      </EmptyState>
    );
  }
  if (data.reason === "no_players" || data.players.length === 0) {
    return (
      <EmptyState icon={Trophy} title="Aucune statistique">
        Personne n'a encore joué sur ce serveur. Minecraft enregistre les statistiques environ toutes les 5 minutes
        et à la déconnexion.
      </EmptyState>
    );
  }
  return (
    <div className="space-y-4">
      {data.history_since && period !== "total" && (
        <Alert>
          <CalendarClock />
          <AlertDescription>
            Historique depuis le {formatDateTime(new Date(data.history_since))} : la période ne compte qu'à partir de
            là.
          </AlertDescription>
        </Alert>
      )}
      {data.skipped > 0 && (
        <p className="text-sm text-muted-foreground">
          {data.skipped} fichier{data.skipped > 1 ? "s" : ""} de statistiques illisible{data.skipped > 1 ? "s" : ""},
          ignoré{data.skipped > 1 ? "s" : ""}.
        </p>
      )}
      <StatsRecords stats={data} onOpen={onOpen} />
      <StatsTable stats={data} onOpen={onOpen} />
    </div>
  );
}

/** Players' statistics: records, ranking and one player's sheet, for a period (ADR 0033). */
export function ServerStats({ server }: { server: ServerItem }) {
  const [params, setParams] = useSearchParams();
  const period = PERIODS.find((item) => item.param === params.get(PERIOD_PARAM))?.id ?? "total";
  const player = params.get(PLAYER_PARAM);

  const update = (changes: Record<string, string | null>) => {
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        for (const [key, value] of Object.entries(changes)) {
          if (value === null) next.delete(key);
          else next.set(key, value);
        }
        return next;
      },
      { replace: true },
    );
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <PeriodPicker
          period={period}
          onChange={(next) => {
            update({ [PERIOD_PARAM]: next === "total" ? null : (PERIODS.find((item) => item.id === next)?.param ?? null) });
          }}
        />
        <p className="text-xs text-muted-foreground">Mis à jour par Minecraft environ toutes les 5 minutes.</p>
      </div>
      {player ? (
        <PlayerStats
          server={server}
          uuid={player}
          period={period}
          onBack={() => {
            update({ [PLAYER_PARAM]: null });
          }}
        />
      ) : (
        <Overview
          server={server}
          period={period}
          onOpen={(uuid) => {
            update({ [PLAYER_PARAM]: uuid });
          }}
        />
      )}
    </div>
  );
}
