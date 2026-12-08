import { ArrowDown } from "lucide-react";
import { useState } from "react";

import type { ServerStats } from "@/api/queries";
import { formatCount, formatDistance, formatTicks } from "@/features/servers/stats/statFormat";
import { formatDateTime } from "@/lib/format";

type Summary = ServerStats["totals"];
type SortKey = keyof Summary;

const COLUMNS: { key: SortKey; label: string; format: (value: number) => string }[] = [
  { key: "play_ticks", label: "Temps de jeu", format: formatTicks },
  { key: "deaths", label: "Morts", format: formatCount },
  { key: "mobs_killed", label: "Mobs tués", format: formatCount },
  { key: "blocks_mined", label: "Blocs minés", format: formatCount },
  { key: "distance_cm", label: "Distance", format: formatDistance },
];

/** Every player, sorted by the column clicked (largest first). */
export function StatsTable({ stats, onOpen }: { stats: ServerStats; onOpen: (uuid: string) => void }) {
  const [sort, setSort] = useState<SortKey>("play_ticks");
  const players = [...stats.players].sort(
    (a, b) => b.summary[sort] - a.summary[sort] || a.name.localeCompare(b.name, "fr"),
  );
  return (
    <div className="overflow-x-auto rounded-xl border bg-card">
      <table className="w-full text-sm">
        <caption className="sr-only">Classement des joueurs</caption>
        <thead>
          <tr className="border-b text-left text-muted-foreground">
            <th scope="col" className="px-4 py-2 font-medium">
              Joueur
            </th>
            {COLUMNS.map((column) => (
              <th
                key={column.key}
                scope="col"
                className="px-4 py-2 text-right font-medium"
                aria-sort={sort === column.key ? "descending" : "none"}
              >
                <button
                  type="button"
                  className={`inline-flex items-center gap-1 hover:text-foreground ${sort === column.key ? "text-primary" : ""}`}
                  onClick={() => {
                    setSort(column.key);
                  }}
                >
                  {column.label}
                  {sort === column.key && <ArrowDown className="size-3" aria-hidden />}
                </button>
              </th>
            ))}
            <th scope="col" className="px-4 py-2 text-right font-medium">
              Dernière fois
            </th>
          </tr>
        </thead>
        <tbody>
          {players.map((player) => (
            <tr key={player.uuid} className="border-b last:border-0">
              <th scope="row" className="px-4 py-2 text-left font-medium">
                <button
                  type="button"
                  className="hover:text-primary hover:underline"
                  onClick={() => {
                    onOpen(player.uuid);
                  }}
                >
                  {player.name}
                </button>
              </th>
              {COLUMNS.map((column) => (
                <td key={column.key} className="px-4 py-2 text-right tabular-nums">
                  {column.format(player.summary[column.key])}
                </td>
              ))}
              <td className="px-4 py-2 text-right whitespace-nowrap text-muted-foreground">
                {formatDateTime(new Date(player.last_seen))}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
