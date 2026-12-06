import { TerminalSquare } from "lucide-react";
import { Link } from "react-router";

import { isFinished, useServerInstall, type ServerItem } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Progressing } from "@/features/servers/create/InstallStep";
import { ReliabilityStatus } from "@/features/servers/ReliabilityStatus";
import { ServerActions } from "@/features/servers/ServerActions";
import { ServerBlock } from "@/features/servers/ServerBlock";
import { ServerStatusBadge } from "@/features/servers/ServerStatusBadge";
import { formatMegabytes, formatTime } from "@/lib/format";
import { DIFFICULTY_LABELS, GAMEMODE_LABELS, JVM_PROFILE_LABELS, SOFTWARE_LABELS } from "@/lib/labels";
import { cn } from "@/lib/utils";

function InstallInProgress({ serverId }: { serverId: string }) {
  const install = useServerInstall(serverId);
  if (!install.data || isFinished(install.data)) return null;
  return <Progressing job={install.data} />;
}

/** ``linked``: shows the way to the server's page (not on that page itself). */
export function ServerCard({ server, linked = true }: { server: ServerItem; linked?: boolean }) {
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
    ["Java", `${String(server.java_major)} · options ${JVM_PROFILE_LABELS[server.jvm_profile].toLowerCase()}`],
  ];
  const { reliability } = server;
  if (reliability.daily_restart_time) rows.push(["Redémarrage", `Chaque jour à ${reliability.daily_restart_time}`]);
  if (reliability.restart_on_crash) rows.push(["Si plantage", "Relancé"]);
  if (reliability.start_with_app) rows.push(["Démarrage", "Avec MineControl"]);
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
    <Card
      aria-label={`Serveur ${server.name}`}
      role="article"
      className={cn("gap-4 transition-shadow", server.status === "running" && "border-primary/40 shadow-glow")}
    >
      <CardHeader className="flex flex-row items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-3">
          <ServerBlock server={server} />
          <CardTitle className="min-w-0 truncate" title={server.name}>
            {linked ? (
              <Link to={`/servers/${server.id}`} className="hover:text-primary hover:underline underline-offset-4">
                {server.name}
              </Link>
            ) : (
              server.name
            )}
          </CardTitle>
        </div>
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
        <ReliabilityStatus server={server} />
        {server.install_state === "installing" && <InstallInProgress serverId={server.id} />}
        {linked && server.install_state === "installed" && (
          <Button asChild variant="outline" size="sm" className="w-full">
            <Link to={`/servers/${server.id}`}>
              <TerminalSquare />
              Console
            </Link>
          </Button>
        )}
      </CardContent>
      <CardFooter className="border-t pt-4 [.border-t]:pt-4">
        <div className="w-full">
          <ServerActions server={server} />
        </div>
      </CardFooter>
    </Card>
  );
}
