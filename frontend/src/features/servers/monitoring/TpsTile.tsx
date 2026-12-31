import { Gauge } from "lucide-react";

import { errorMessage } from "@/api/client";
import { useMeasureTps, useVitals, type ServerMetrics, type TpsMeasure } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { ResourceCard } from "@/features/dashboard/ResourceCard";
import { currentSample } from "@/features/servers/vitals/vitals";
import { formatTime } from "@/lib/format";

const DECIMAL = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });

const STATES: Record<NonNullable<TpsMeasure["state"]>, string | null> = {
  normal: null,
  lagging: "Le serveur ne suit pas le rythme.",
  frozen: "Le temps du jeu est figé (/tick freeze).",
  sprinting: "Le jeu est accéléré (/tick sprint).",
};

function Measured({ tps }: { tps: TpsMeasure }) {
  const state = tps.state ? STATES[tps.state] : null;
  return (
    <>
      Mesuré à {formatTime(new Date(tps.measured_at))} avec « {tps.command} »
      {tps.mspt !== null && ` · ${DECIMAL.format(tps.mspt)} ms par tick`}.{state && ` ${state}`}
    </>
  );
}

/** Ticks per second, live when the diagnosis knows them (ADR 0104). */
export function TpsTile({ metrics }: { metrics: ServerMetrics }) {
  const vitals = useVitals(metrics.server_id).data;
  const live = metrics.live && vitals ? (currentSample(vitals)?.tps ?? null) : null;
  if (live === null || !vitals) return <AskedTps metrics={metrics} />;
  const target = vitals.target_tps ?? 20;
  return (
    <ResourceCard
      grouped
      title="TPS"
      icon={Gauge}
      value={
        <span>
          {DECIMAL.format(live)}
          <span className="text-base font-normal text-muted-foreground"> / {DECIMAL.format(target)}</span>
        </span>
      }
      percent={Math.min((live / target) * 100, 100)}
      detail={`En direct, toutes les ${String(vitals.settings.interval_seconds)} secondes.`}
    />
  );
}

/** Measured only when the user asks, with a console command (ADR 0021). */
function AskedTps({ metrics }: { metrics: ServerMetrics }) {
  const measure = useMeasureTps(metrics.server_id);
  const tps = metrics.tps ?? null;
  const running = metrics.status === "running";

  let detail;
  if (measure.error) {
    detail = (
      <span className="text-destructive" role="alert">
        {errorMessage(measure.error)}
      </span>
    );
  } else if (tps) {
    detail = <Measured tps={tps} />;
  } else {
    detail = running
      ? "Sur demande depuis la console."
      : "Disponible quand le serveur est prêt.";
  }

  return (
    <ResourceCard
      grouped
      title="TPS"
      icon={Gauge}
      value={
        <span className="flex flex-wrap items-center justify-between gap-2">
          {tps ? (
            <span>
              {DECIMAL.format(tps.tps)}
              <span className="text-base font-normal text-muted-foreground"> / {DECIMAL.format(tps.target)}</span>
            </span>
          ) : (
            <span className="text-base text-muted-foreground">Non mesuré</span>
          )}
          {running && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={measure.isPending}
              onClick={() => {
                measure.mutate();
              }}
            >
              {measure.isPending ? "Mesure…" : "Mesurer"}
            </Button>
          )}
        </span>
      }
      percent={tps && tps.target > 0 ? Math.min((tps.tps / tps.target) * 100, 100) : undefined}
      detail={detail}
    />
  );
}
