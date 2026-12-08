import { ArrowLeft, Search } from "lucide-react";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis, type TooltipContentProps } from "recharts";

import { usePlayerStats, type PlayerStats as Player, type ServerItem, type StatsPeriod } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  CATEGORY_TITLES,
  formatCount,
  formatDistance,
  formatTicks,
  formatValue,
} from "@/features/servers/stats/statFormat";
import { formatDate, formatDateTime } from "@/lib/format";

const AXIS_TICK = { fill: "var(--muted-foreground)", fontSize: 11 };

function Tile({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border bg-card px-4 py-3">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="text-lg font-semibold tabular-nums">{value}</p>
    </div>
  );
}

function DayTooltip({ active, payload, label }: TooltipContentProps) {
  const value = payload[0]?.value;
  if (!active || typeof label !== "string" || typeof value !== "number") return null;
  return (
    <div className="rounded-md border bg-popover px-3 py-2 text-xs shadow-md">
      <div className="mb-1 text-muted-foreground">{formatDate(new Date(label))}</div>
      <div className="font-medium tabular-nums">{formatTicks(value)}</div>
    </div>
  );
}

/** Time played each day: one series, violet bars. */
function DailyPlay({ player }: { player: Player }) {
  const days = player.daily_play;
  return (
    <Card className="gap-3">
      <CardHeader>
        <CardTitle className="text-sm font-medium">Temps de jeu par jour</CardTitle>
      </CardHeader>
      <CardContent>
        {days.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            La courbe se remplit jour après jour, à partir des photos que MineControl prend des statistiques.
          </p>
        ) : (
          <div className="h-40" role="img" aria-label={`Temps de jeu sur ${String(days.length)} jours`}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={days} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
                <CartesianGrid vertical={false} stroke="var(--border)" />
                <XAxis
                  dataKey="day"
                  tickFormatter={(day: string) => formatDate(new Date(day))}
                  tick={AXIS_TICK}
                  tickLine={false}
                  axisLine={false}
                  minTickGap={24}
                />
                <YAxis tickFormatter={formatTicks} tick={AXIS_TICK} tickLine={false} axisLine={false} width={64} />
                <Tooltip content={DayTooltip} cursor={{ fill: "var(--accent)" }} isAnimationActive={false} />
                <Bar dataKey="ticks" fill="var(--chart-1)" radius={[4, 4, 0, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function Categories({ player }: { player: Player }) {
  const [query, setQuery] = useState("");
  const needle = query.trim().toLocaleLowerCase("fr");
  const categories = player.categories
    .map((category) => ({
      ...category,
      items: needle ? category.items.filter((item) => item.label.toLocaleLowerCase("fr").includes(needle)) : category.items,
    }))
    .filter((category) => category.items.length > 0);
  return (
    <section aria-label="Toutes les statistiques" className="space-y-3">
      <div className="relative max-w-sm">
        <Search className="absolute top-2.5 left-2.5 size-4 text-muted-foreground" aria-hidden />
        <Input
          type="search"
          className="pl-8"
          placeholder="Rechercher (ex. diamant)"
          aria-label="Rechercher une statistique"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
          }}
        />
      </div>
      {categories.length === 0 && <p className="text-sm text-muted-foreground">Aucune statistique ne correspond.</p>}
      {categories.map((category) => {
        const top = Math.max(...category.items.map((item) => item.value), 1);
        return (
          <details key={category.category} className="group rounded-xl border bg-card px-4 py-3" open={needle !== ""}>
            <summary className="flex cursor-pointer list-none items-center gap-2 font-medium [&::-webkit-details-marker]:hidden">
              {CATEGORY_TITLES[category.category] ?? category.category}
              <span className="text-sm font-normal text-muted-foreground">({category.items.length})</span>
              <span className="ml-auto text-xs text-muted-foreground group-open:hidden">Afficher</span>
            </summary>
            <ul className="mt-3 space-y-1.5">
              {category.items.map((item) => (
                <li key={item.id} className="grid grid-cols-[minmax(0,12rem)_1fr_auto] items-center gap-3 text-sm">
                  <span className={`truncate ${item.translated ? "" : "text-muted-foreground"}`} title={item.id}>
                    {item.label}
                  </span>
                  <span className="h-2 rounded-full bg-muted" aria-hidden>
                    <span
                      className="block h-2 rounded-full bg-primary"
                      style={{ width: `${String(Math.max(2, (item.value / top) * 100))}%` }}
                    />
                  </span>
                  <span className="tabular-nums">{formatValue(item.value, item.unit)}</span>
                </li>
              ))}
            </ul>
          </details>
        );
      })}
    </section>
  );
}

/** One player's sheet: key figures, time played each day, then everything by theme. */
export function PlayerStats({
  server,
  uuid,
  period,
  onBack,
}: {
  server: ServerItem;
  uuid: string;
  period: StatsPeriod;
  onBack: () => void;
}) {
  const stats = usePlayerStats(server, uuid, period);
  const back = (
    <Button variant="ghost" size="sm" className="-ml-2" onClick={onBack}>
      <ArrowLeft />
      Classement
    </Button>
  );
  if (stats.isPending) {
    return (
      <div className="space-y-3" aria-busy="true" aria-label="Chargement">
        {back}
        <Skeleton className="h-24" />
        <Skeleton className="h-40" />
      </div>
    );
  }
  if (stats.isError) {
    return (
      <div className="space-y-3">
        {back}
        <ErrorState title="Statistiques indisponibles" error={stats.error} onRetry={() => void stats.refetch()} />
      </div>
    );
  }
  const player = stats.data;
  const { summary } = player;
  return (
    <div className="space-y-4">
      {back}
      <div className="flex flex-wrap items-baseline gap-x-3">
        <h2 className="text-xl font-semibold">{player.name}</h2>
        <span className="text-sm text-muted-foreground">
          vu pour la dernière fois le {formatDateTime(new Date(player.last_seen))}
        </span>
      </div>
      <div className="grid gap-3 sm:grid-cols-3 xl:grid-cols-5">
        <Tile label="Temps de jeu" value={formatTicks(summary.play_ticks)} />
        <Tile label="Morts" value={formatCount(summary.deaths)} />
        <Tile label="Mobs tués" value={formatCount(summary.mobs_killed)} />
        <Tile label="Blocs minés" value={formatCount(summary.blocks_mined)} />
        <Tile label="Distance" value={formatDistance(summary.distance_cm)} />
      </div>
      <DailyPlay player={player} />
      <Categories player={player} />
    </div>
  );
}
