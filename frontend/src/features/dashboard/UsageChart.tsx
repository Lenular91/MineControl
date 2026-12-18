import { Activity } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  type TooltipContentProps,
} from "recharts";

import { EmptyState } from "@/components/states/EmptyState";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { UsageSample } from "@/features/dashboard/useUsageHistory";
import { formatPercent, formatTime } from "@/lib/format";

// The same strokes in the graph, legend and tooltip also work without color.
const SERIES = [
  { key: "cpu", label: "CPU", color: "var(--chart-1)", dash: "none" },
  { key: "memory", label: "Mémoire", color: "var(--chart-2)", dash: "6 4" },
] as const;

function SeriesSample({ series }: { series: (typeof SERIES)[number] }) {
  return (
    <svg aria-hidden width="16" height="4" className="shrink-0">
      <path d="M0 2H16" stroke={series.color} strokeWidth={2} strokeDasharray={series.dash} />
    </svg>
  );
}

function ChartTooltip({ active, payload, label }: TooltipContentProps) {
  if (!active || payload.length === 0 || typeof label !== "number") return null;
  return (
    <div className="rounded-md border bg-popover px-3 py-2 text-xs shadow-md">
      <div className="mb-1 text-muted-foreground">{formatTime(new Date(label))}</div>
      {SERIES.map((series) => {
        const { key, label: name } = series;
        const item = payload.find((entry) => entry.dataKey === key);
        if (typeof item?.value !== "number") return null;
        return (
          <div key={key} className="flex items-center gap-2">
            <SeriesSample series={series} />
            <span>{name}</span>
            <span className="ml-auto pl-4 font-medium tabular-nums">{formatPercent(item.value)}</span>
          </div>
        );
      })}
    </div>
  );
}

function Legend({ last }: { last: UsageSample | undefined }) {
  return (
    <ul className="flex flex-wrap gap-4 text-xs text-muted-foreground" aria-label="Légende">
      {SERIES.map((series) => (
        <li key={series.key} className="flex items-center gap-2">
          <SeriesSample series={series} />
          {series.label}
          {last && (
            <span className="font-medium text-foreground tabular-nums">
              {formatPercent(last[series.key])}
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}

export function UsageChart({ history }: { history: UsageSample[] }) {
  const last = history.at(-1);

  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3">
        <div className="space-y-1.5">
          <CardTitle>Utilisation CPU et mémoire</CardTitle>
          <CardDescription>Mesures prises depuis l'ouverture de cette page.</CardDescription>
        </div>
        <Legend last={last} />
      </CardHeader>
      <CardContent>
        {history.length < 2 ? (
          <EmptyState icon={Activity} title="Collecte des mesures…">
            La courbe apparaît après quelques secondes.
          </EmptyState>
        ) : (
          <div
            className="h-64"
            role="img"
            aria-label={`Utilisation CPU et mémoire sur ${String(history.length)} mesures`}
          >
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={history} margin={{ top: 8, right: 8, bottom: 0, left: -16 }}>
                <CartesianGrid vertical={false} stroke="var(--border)" />
                <XAxis
                  dataKey="time"
                  type="number"
                  scale="time"
                  domain={["dataMin", "dataMax"]}
                  tickFormatter={(time: number) => formatTime(new Date(time))}
                  tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                  tickLine={false}
                  axisLine={false}
                  minTickGap={48}
                />
                <YAxis
                  domain={[0, 100]}
                  ticks={[0, 25, 50, 75, 100]}
                  tickFormatter={(value: number) => `${String(value)} %`}
                  tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
                  tickLine={false}
                  axisLine={false}
                />
                <Tooltip
                  content={ChartTooltip}
                  cursor={{ stroke: "var(--muted-foreground)", strokeDasharray: "3 3" }}
                  isAnimationActive={false}
                />
                {SERIES.map(({ key, label, color, dash }) => (
                  <Line
                    key={key}
                    dataKey={key}
                    name={label}
                    type="monotone"
                    stroke={color}
                    strokeDasharray={dash}
                    strokeWidth={2}
                    dot={false}
                    activeDot={{ r: 4, stroke: "var(--card)", strokeWidth: 2 }}
                    isAnimationActive={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
