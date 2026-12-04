import { isFinished, useServerInstall, type ServerItem } from "@/api/queries";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Progressing } from "@/features/servers/create/InstallStep";
import { ServerActions } from "@/features/servers/ServerActions";
import { ServerStatusBadge } from "@/features/servers/ServerStatusBadge";
import { formatMegabytes, formatTime } from "@/lib/format";
import { DIFFICULTY_LABELS, GAMEMODE_LABELS, SOFTWARE_LABELS } from "@/lib/labels";

function InstallInProgress({ serverId }: { serverId: string }) {
  const install = useServerInstall(serverId);
  if (!install.data || isFinished(install.data)) return null;
  return <Progressing job={install.data} />;
}

export function ServerCard({ server }: { server: ServerItem }) {
  const rows: [string, string][] = [
    [
      "Logiciel",
      `${SOFTWARE_LABELS[server.software]} ${server.minecraft_version}${
        server.software_build ? ` (build ${String(server.software_build)})` : ""
      }`,
    ],
    ["Port", String(server.port)],
    ["Mémoire", `${formatMegabytes(server.memory_min_mb)} – ${formatMegabytes(server.memory_max_mb)}`],
    ["Joueurs max", String(server.max_players)],
    ["Mode", `${GAMEMODE_LABELS[server.gamemode]} · ${DIFFICULTY_LABELS[server.difficulty]}`],
    ["Java", String(server.java_major)],
  ];
  const process = server.process;
  if (process) {
    rows.push(
      ["Processus", `PID ${String(process.pid)}`],
      [
        process.ready_at ? "Prêt depuis" : "Lancé à",
        formatTime(new Date(process.ready_at ?? process.started_at)),
      ],
    );
  }

  return (
    <Card aria-label={`Serveur ${server.name}`} role="article" className="gap-4">
      <CardHeader className="flex flex-row items-start justify-between gap-2">
        <CardTitle className="min-w-0 truncate" title={server.name}>
          {server.name}
        </CardTitle>
        <ServerStatusBadge server={server} />
      </CardHeader>
      <CardContent className="flex-1 space-y-4">
        <dl className="grid gap-2 text-sm">
          {rows.map(([label, value]) => (
            <div key={label} className="flex justify-between gap-4">
              <dt className="text-muted-foreground">{label}</dt>
              <dd className="truncate text-right font-medium tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
        {server.install_state === "installing" && <InstallInProgress serverId={server.id} />}
      </CardContent>
      <CardFooter className="border-t pt-4 [.border-t]:pt-4">
        <div className="w-full">
          <ServerActions server={server} />
        </div>
      </CardFooter>
    </Card>
  );
}
