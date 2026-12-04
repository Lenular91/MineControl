import type { ServerItem } from "@/api/queries";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ServerStatusBadge } from "@/features/servers/ServerStatusBadge";
import { formatMegabytes } from "@/lib/format";
import {
  DIFFICULTY_LABELS,
  GAMEMODE_LABELS,
  SOFTWARE_LABELS,
} from "@/lib/labels";

export function ServerCard({ server }: { server: ServerItem }) {
  const rows: [string, string][] = [
    [
      "Logiciel",
      `${SOFTWARE_LABELS[server.software]} ${server.minecraft_version}${
        server.software_build ? ` (build ${String(server.software_build)})` : ""
      }`,
    ],
    ["Port", String(server.port)],
    [
      "Mémoire",
      `${formatMegabytes(server.memory_min_mb)} – ${formatMegabytes(server.memory_max_mb)}`,
    ],
    ["Joueurs max", String(server.max_players)],
    [
      "Mode",
      `${GAMEMODE_LABELS[server.gamemode]} · ${DIFFICULTY_LABELS[server.difficulty]}`,
    ],
    ["Java", String(server.java_major)],
  ];
  return (
    <Card aria-label={`Serveur ${server.name}`} role="article">
      <CardHeader className="flex flex-row items-start justify-between gap-2">
        <CardTitle className="min-w-0 truncate" title={server.name}>
          {server.name}
        </CardTitle>
        <ServerStatusBadge server={server} />
      </CardHeader>
      <CardContent>
        <dl className="grid gap-2 text-sm">
          {rows.map(([label, value]) => (
            <div key={label} className="flex justify-between gap-4">
              <dt className="text-muted-foreground">{label}</dt>
              <dd className="truncate text-right font-medium">{value}</dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  );
}
