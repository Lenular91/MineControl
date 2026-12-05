import { Activity } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  type TooltipContentProps,
} from "recharts";

import type { ServerMetrics } from "@/api/queries";
import { EmptyState } from "@/components/states/EmptyState";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatBytes, formatPercent, formatTime } from "@/lib/format";

interface Point {
  time: number;
  cpu: number | null;
  memory: number;
  players: number | null;
}

interface ChartSpec {
  key: "cpu" | "memory" | "players";
  title: string;
  color: string;
  format: (value: number) => string;
}

// One measure per chart (never two scales on one axis). Colours follow the
// dashboard: CPU violet, memory teal (validated palette, see index.css).
const CPU: ChartSpec = { key: "cpu", title: "Processeur", color: "var(--chart-1)", format: formatPercent };
const MEMORY: ChartSpec = { key: "memory", title: "Mémoire", color: "var(--chart-2)", format: formatBytes };
const PLAYERS: ChartSpec = {
  key: "players",
  title: "Joueurs",
  color: "var(--chart-1)",
  format: (value) => String(value),
};

const AXIS_TICK = { fill: "var(--muted-foreground)", fontSize: 11 };

function tooltipFor(spec: ChartSpec) {
  return function ChartTooltip({ active, payload, label }: TooltipContentProps) {
    const value = payload[0]?.value;
    if (!active || typeof label !== "number" || typeof value !== "number") return null;
    return (
      <div className="rounded-md border bg-popover px-3 py-2 text-xs shadow-md">
        <div className="mb-1 text-muted-foreground">{formatTime(new Date(label))}</div>
        <div className="flex items-center gap-2">
          <span className="h-0.5 w-3 rounded-full" style={{ background: spec.color }} aria-hidden />
          <span>{spec.title}</span>
          <span className="ml-auto pl-4 font-medium tabular-nums">{spec.format(value)}</span>
        </div>
      </div>
    );
  };
}

function niceMax(value: number, step: number): number {
  return Math.max(step, Math.ceil(value / step) * step);
}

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

function MetricChart({
  spec,
  points,
  domain,
  ticks,
  reference,
  step = false,
}: {
  spec: ChartSpec;
  points: Point[];
  domain: [number, number];
  ticks?: number[];
  reference?: { value: number; label: string };
  step?: boolean;
}) {
  const last = points.findLast((point) => point[spec.key] !== null)?.[spec.key];
  return (
    <Card className="min-w-0 gap-3">
      <CardHeader className="flex flex-row items-baseline justify-between gap-2">
        <CardTitle className="text-sm font-medium">{spec.title}</CardTitle>
        {last != null && <span className="text-sm font-semibold tabular-nums">{spec.format(last)}</span>}
      </CardHeader>
      <CardContent>
        <div
          className="h-40"
          role="img"
          aria-label={`${spec.title} sur ${String(points.length)} mesures${
            last != null ? `, dernière valeur ${spec.format(last)}` : ""
          }`}
        >
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={points} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--border)" />
              <XAxis
                dataKey="time"
                type="number"
                scale="time"
                domain={["dataMin", "dataMax"]}
                tickFormatter={(time: number) => formatTime(new Date(time))}
                tick={AXIS_TICK}
                tickLine={false}
                axisLine={false}
                minTickGap={48}
              />
              <YAxis
                domain={domain}
                {...(ticks ? { ticks } : {})}
                allowDecimals={spec.key !== "players"}
                tickFormatter={spec.format}
                tick={AXIS_TICK}
                tickLine={false}
                axisLine={false}
                width={64}
              />
              {reference && (
                <ReferenceLine
                  y={reference.value}
                  stroke="var(--muted-foreground)"
                  strokeDasharray="4 4"
                  label={{ value: reference.label, position: "insideTopRight", fill: "var(--muted-foreground)", fontSize: 11 }}
                />
              )}
              <Tooltip
                content={tooltipFor(spec)}
                cursor={{ stroke: "var(--muted-foreground)", strokeDasharray: "3 3" }}
                isAnimationActive={false}
              />
              <Line
                dataKey={spec.key}
                name={spec.title}
                type={step ? "stepAfter" : "monotone"}
                stroke={spec.color}
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 4, stroke: "var(--card)", strokeWidth: 2 }}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  );
}

/** The last hour of a server (or of its last run), one chart per measure. */
export function MetricCharts({ metrics }: { metrics: ServerMetrics }) {
  const points: Point[] = metrics.samples.map((sample) => ({
    time: Date.parse(sample.at),
    cpu: sample.cpu_percent,
    memory: sample.memory_bytes,
    players: sample.players,
  }));
  const description = metrics.live
    ? "Dernière heure, une mesure toutes les 5 secondes."
    : "Dernière exécution du serveur, depuis le lancement de MineControl.";

  return (
    <section aria-label="Historique des mesures" className="space-y-3">
      <div>
        <h2 className="font-semibold">Historique</h2>
        <p className="text-sm text-muted-foreground">{description}</p>
      </div>
      {points.length < 2 ? (
        <EmptyState icon={Activity} title={metrics.live ? "Collecte des mesures…" : "Aucune mesure"}>
          {metrics.live
            ? "Les courbes apparaissent après quelques mesures."
            : "Démarrez le serveur pour suivre son processeur, sa mémoire et ses joueurs."}
        </EmptyState>
      ) : (
        <div className="grid gap-4 lg:grid-cols-3">
          <MetricChart
            spec={CPU}
            points={points}
            {...cpuScale(Math.max(...points.map((point) => point.cpu ?? 0)))}
          />
          <MetricChart
            spec={MEMORY}
            points={points}
            {...memoryScale(Math.max(...points.map((point) => point.memory), metrics.memory_max_bytes) * 1.05)}
            reference={{ value: metrics.memory_max_bytes, label: "Max. Java" }}
          />
          <MetricChart
            spec={PLAYERS}
            points={points}
            domain={[0, niceMax(Math.max(...points.map((point) => point.players ?? 0)) + 1, 2)]}
            step
          />
        </div>
      )}
    </section>
  );
}
