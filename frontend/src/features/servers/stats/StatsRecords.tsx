import type { ServerStats } from "@/api/queries";
import { Card, CardContent } from "@/components/ui/card";
import { RECORDS, formatCount, formatDistance, formatTicks } from "@/features/servers/stats/statFormat";

/** The best of each category, like trophies; never awarded at zero. */
export function StatsRecords({ stats, onOpen }: { stats: ServerStats; onOpen: (uuid: string) => void }) {
  const { totals } = stats;
  return (
    <section aria-label="Records" className="space-y-3">
      {stats.records.length > 0 ? (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {stats.records.map((record) => {
            const { title, icon: Icon, format } = RECORDS[record.kind];
            return (
              <Card key={record.kind} className="gap-1 py-4">
                <CardContent className="flex items-center gap-3 px-4">
                  <div className="rounded-lg bg-accent p-2 text-primary">
                    <Icon className="size-5" aria-hidden />
                  </div>
                  <div className="min-w-0">
                    <p className="text-xs text-muted-foreground">{title}</p>
                    <button
                      type="button"
                      className="truncate font-semibold hover:text-primary hover:underline"
                      onClick={() => {
                        onOpen(record.player_uuid);
                      }}
                    >
                      {record.player_name}
                    </button>
                    <p className="text-sm tabular-nums text-muted-foreground">{format(record.value)}</p>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">Pas encore de record sur cette période.</p>
      )}
      <p className="text-sm text-muted-foreground">
        Totaux du serveur : {formatTicks(totals.play_ticks)} jouées · {formatCount(totals.deaths)} morts ·{" "}
        {formatCount(totals.blocks_mined)} blocs minés · {formatCount(totals.mobs_killed)} mobs tués ·{" "}
        {formatDistance(totals.distance_cm)} parcourus
      </p>
    </section>
  );
}
