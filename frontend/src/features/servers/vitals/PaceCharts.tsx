import type { Vitals } from "@/api/queries";
import { HistoryChart } from "@/features/servers/monitoring/HistoryChart";
import { niceMax } from "@/features/servers/monitoring/scale";

import { formatMs, formatNumber, tickBudget } from "./vitals";

/** The pace and the length of the ticks over time. A hole: it was not known then. */
export function PaceCharts({ vitals }: { vitals: Vitals }) {
  const target = vitals.target_tps ?? 20;
  const times = vitals.samples.map((sample) => Date.parse(sample.at));
  const p95 = vitals.samples.map((sample) => sample.p95_ms);
  const top = niceMax(Math.max(tickBudget(vitals.target_tps), ...p95.map((ms) => ms ?? 0)), 25);
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <HistoryChart
        title="TPS"
        color="var(--chart-1)"
        format={formatNumber}
        times={times}
        values={vitals.samples.map((sample) => sample.tps)}
        domain={[0, target]}
        ticks={[0, target / 2, target]}
      />
      <HistoryChart
        title="Durée d’un pas (P95)"
        color="var(--chart-1)"
        format={formatMs}
        times={times}
        values={p95}
        domain={[0, top]}
        ticks={[0, top / 2, top]}
      />
    </div>
  );
}
