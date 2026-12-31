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

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatTime } from "@/lib/format";

interface HistoryChartProps {
  title: string;
  color: string;
  format: (value: number) => string;
  /** When each value was measured, oldest first. */
  times: number[];
  /** null: not known then. The line stops there, it never falls to zero. */
  values: (number | null)[];
  domain: [number, number];
  ticks?: number[];
  whole?: boolean;
}

const AXIS_TICK = { fill: "var(--muted-foreground)", fontSize: 11 };

function tooltipFor({ title, color, format }: Pick<HistoryChartProps, "title" | "color" | "format">) {
  return function ChartTooltip({ active, payload, label }: TooltipContentProps) {
    const value = payload[0]?.value;
    if (!active || typeof label !== "number" || typeof value !== "number") return null;
    return (
      <div className="rounded-md border bg-popover px-3 py-2 text-xs shadow-md">
        <div className="mb-1 text-muted-foreground">{formatTime(new Date(label))}</div>
        <div className="flex items-center gap-2">
          <span className="h-0.5 w-3 rounded-full" style={{ background: color }} aria-hidden />
          <span>{title}</span>
          <span className="ml-auto pl-4 font-medium tabular-nums">{format(value)}</span>
        </div>
      </div>
    );
  };
}

/** One measure over time (never two scales on one axis). */
export function HistoryChart({ title, color, format, times, values, domain, ticks, whole = false }: HistoryChartProps) {
  const points = times.map((time, index) => ({ time, value: values[index] ?? null }));
  const last = values.findLast((value) => value !== null);
  return (
    <Card className="min-w-0 gap-3">
      <CardHeader className="flex flex-row items-baseline justify-between gap-2">
        <CardTitle className="text-sm font-medium">{title}</CardTitle>
        {last != null && <span className="text-sm font-semibold tabular-nums">{format(last)}</span>}
      </CardHeader>
      <CardContent>
        <div
          className="h-40"
          role="img"
          aria-label={`${title} sur ${String(points.length)} mesures${
            last != null ? `, dernière valeur ${format(last)}` : ""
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
                allowDecimals={!whole}
                tickFormatter={format}
                tick={AXIS_TICK}
                tickLine={false}
                axisLine={false}
                width={64}
              />
              <Tooltip
                content={tooltipFor({ title, color, format })}
                cursor={{ stroke: "var(--muted-foreground)", strokeDasharray: "3 3" }}
                isAnimationActive={false}
              />
              <Line
                dataKey="value"
                name={title}
                type={whole ? "stepAfter" : "monotone"}
                stroke={color}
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
