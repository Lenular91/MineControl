import { Settings2 } from "lucide-react";
import type { ReactNode } from "react";

import type { Vitals, VitalsSample } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { formatTime } from "@/lib/format";
import { TONE_ICON, TONE_TEXT } from "@/lib/tones";
import { cn } from "@/lib/utils";

import { currentSample, formatMs, formatNumber, lane, tickBudget, verdict } from "./vitals";

/** One hue, darker for what is usual: the same figures are written under the line. */
const FIGURES = [
  { key: "p99", field: "p99_ms", label: "99 pas sur 100 (P99)", swatch: "bg-chart-1/30" },
  { key: "p95", field: "p95_ms", label: "95 pas sur 100 (P95)", swatch: "bg-chart-1/60" },
  { key: "average", field: "average_ms", label: "En moyenne", swatch: "bg-chart-1" },
] as const;

/** The time a tick takes, against the time it may take. */
function TickLane({ sample, target }: { sample: VitalsSample; target: number | null }) {
  const places = lane(sample, target);
  const budget = tickBudget(target);
  const figures = FIGURES.filter(({ field }) => sample[field] !== null);
  if (figures.length === 0) return null;
  const said = [...figures].reverse().map(({ field, label }) => `${label} ${formatMs(sample[field] ?? 0)}`);
  return (
    <div className="space-y-3">
      <div role="img" aria-label={`Durée d’un pas du jeu. ${said.join(", ")}. Durée prévue : ${formatMs(budget)}.`}>
        <div className="relative h-7">
          <div className="absolute inset-0 overflow-hidden rounded-md bg-muted">
            <div className="absolute inset-y-0 right-0 bg-destructive/15" style={{ left: `${String(places.budget)}%` }} />
            {figures.map(({ key, swatch }) => (
              <div
                key={key}
                className={cn("absolute inset-y-0 left-0 min-w-0.5 rounded-r-md transition-[width] motion-reduce:transition-none", swatch)}
                style={{ width: `${String(places[key] ?? 0)}%` }}
              />
            ))}
          </div>
          <div className="absolute -inset-y-1 w-0.5 -translate-x-1/2 rounded-full bg-foreground" style={{ left: `${String(places.budget)}%` }} />
        </div>
        <div className="relative mt-2 h-4 text-xs text-muted-foreground" aria-hidden>
          <span className="absolute -translate-x-full pr-1.5 whitespace-nowrap" style={{ left: `max(${String(places.budget)}%, 8rem)` }}>
            {formatMs(budget)} prévues
          </span>
        </div>
      </div>
      <dl className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
        {[...figures].reverse().map(({ key, field, label, swatch }) => (
          <div key={key} className="flex items-center gap-2">
            <span className={cn("size-2.5 shrink-0 rounded-sm", swatch)} aria-hidden />
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="font-medium tabular-nums">{formatMs(sample[field] ?? 0)}</dd>
          </div>
        ))}
        {sample.longest_ms !== null && (
          <div className="flex items-center gap-2">
            <dt className="text-muted-foreground">Le plus long</dt>
            <dd className="font-medium tabular-nums">{formatMs(sample.longest_ms)}</dd>
          </div>
        )}
      </dl>
    </div>
  );
}

/** Whether the game keeps its pace, in words first, then in figures. */
export function PaceCard({ vitals, settingsOpen, onSettings, children }: {
  vitals: Vitals;
  settingsOpen: boolean;
  onSettings: () => void;
  children?: ReactNode;
}) {
  const said = verdict(vitals);
  const sample = currentSample(vitals);
  const Icon = TONE_ICON[said.tone];
  return (
    <Card className="gap-5 py-5">
      <CardContent className="space-y-5 px-5">
        <div className="flex flex-wrap items-start gap-x-6 gap-y-3">
          <div className="flex min-w-0 flex-1 basis-64 items-start gap-3" role="status">
            <Icon className={cn("mt-1 size-5 shrink-0", TONE_TEXT[said.tone])} aria-hidden />
            <div className="min-w-0 space-y-1">
              <h2 className="text-lg leading-snug font-semibold">{said.title}</h2>
              <p className="text-sm text-muted-foreground">{said.text}</p>
            </div>
          </div>
          {sample?.tps != null && (
            <p className="text-sm text-muted-foreground tabular-nums">
              <span className="text-2xl font-semibold text-foreground">{formatNumber(sample.tps)}</span> / {formatNumber(vitals.target_tps ?? 20)} TPS
            </p>
          )}
          <Button type="button" variant="outline" size="sm" aria-expanded={settingsOpen} onClick={onSettings}>
            <Settings2 aria-hidden />
            Régler
          </Button>
        </div>
        {children}
        {sample && <TickLane sample={sample} target={vitals.target_tps} />}
        {sample && (
          <p className="text-xs text-muted-foreground">
            Le jeu avance par petits pas, 20 par seconde (TPS). La barre montre leur durée (MSPT). Mesuré à {formatTime(new Date(sample.at))}, toutes les{" "}
            {vitals.settings.interval_seconds} secondes, sans rien écrire dans la console.
          </p>
        )}
      </CardContent>
    </Card>
  );
}
