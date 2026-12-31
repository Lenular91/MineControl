import { Activity } from "lucide-react";

import type { ServerMetrics } from "@/api/queries";
import { EmptyState } from "@/components/states/EmptyState";
import { HistoryChart } from "@/features/servers/monitoring/HistoryChart";
import { niceMax } from "@/features/servers/monitoring/scale";
import { formatBytes, formatPercent } from "@/lib/format";

// Colours follow the dashboard: the theme's two series (contrast checked by
// npm run check:contrast).

/** Percent ticks: 0, half and top, the top a multiple of 10. */
function cpuScale(max: number): { domain: [number, number]; ticks: number[] } {
  const top = niceMax(max, 10);
  return { domain: [0, top], ticks: [0, top / 2, top] };
}

const MIB = 2 ** 20;

/** Round memory ticks: every 256 Mo, 512 Mo, 1 Go… so that at most 5 fit. */
function memoryScale(max: number): { domain: [number, number]; ticks: number[] } {
  let step = 256 * MIB;
  while (max / step > 4) step *= 2;
  const top = niceMax(max, step);
  const ticks = Array.from({ length: Math.round(top / step) + 1 }, (_, index) => index * step);
  return { domain: [0, top], ticks };
}

/** The last hour of a server (or of its last run), one chart per measure. */
export function MetricCharts({ metrics }: { metrics: ServerMetrics }) {
  const { samples } = metrics;
  const times = samples.map((sample) => Date.parse(sample.at));
  const description = metrics.live
    ? "Dernière heure, une mesure toutes les 5 secondes."
    : "Dernière exécution du serveur, depuis le lancement de MineControl.";

  return (
    <section aria-label="Historique des mesures" className="space-y-3">
      <div>
        <h2 className="font-semibold">Historique</h2>
        <p className="text-sm text-muted-foreground">{description}</p>
      </div>
      {samples.length < 2 ? (
        <EmptyState icon={Activity} title={metrics.live ? "Collecte des mesures…" : "Aucune mesure"}>
          {metrics.live
            ? "Les courbes apparaissent après quelques mesures."
            : "Démarrez le serveur pour suivre son processeur, sa mémoire et ses joueurs."}
        </EmptyState>
      ) : (
        <div className="grid gap-4 lg:grid-cols-3">
          <HistoryChart
            title="Processeur"
            color="var(--chart-1)"
            format={formatPercent}
            times={times}
            values={samples.map((sample) => sample.cpu_percent)}
            {...cpuScale(Math.max(...samples.map((sample) => sample.cpu_percent ?? 0)))}
          />
          <HistoryChart
            title="Mémoire"
            color="var(--chart-2)"
            format={formatBytes}
            times={times}
            values={samples.map((sample) => sample.memory_bytes)}
            {...memoryScale(Math.max(...samples.map((sample) => sample.memory_bytes)) * 1.05)}
          />
          <HistoryChart
            title="Joueurs"
            color="var(--chart-1)"
            format={String}
            times={times}
            values={samples.map((sample) => sample.players)}
            domain={[0, niceMax(Math.max(...samples.map((sample) => sample.players ?? 0)) + 1, 2)]}
            whole
          />
        </div>
      )}
    </section>
  );
}
