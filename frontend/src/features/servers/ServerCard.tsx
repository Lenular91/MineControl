import { TerminalSquare } from "lucide-react";
import { Link } from "react-router";

import { isFinished, useServerInstall, type ServerItem } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Progressing } from "@/features/servers/create/InstallStep";
import { ReliabilityStatus } from "@/features/servers/ReliabilityStatus";
import { ServerActions } from "@/features/servers/ServerActions";
import { ServerLogo } from "@/features/servers/ServerLogo";
import { ServerStatusBadge } from "@/features/servers/ServerStatusBadge";
import { serverFacts } from "@/features/servers/serverFacts";
import { cn } from "@/lib/utils";

export function InstallInProgress({ serverId }: { serverId: string }) {
  const install = useServerInstall(serverId);
  if (!install.data || isFinished(install.data)) return null;
  return <Progressing job={install.data} />;
}

export function ServerCard({ server }: { server: ServerItem }) {
  const { software, config, activity } = serverFacts(server);
  const rows: [string, string][] = [["Logiciel", software], ["Port", String(server.port)], ...config, ...activity];

  return (
    <Card
      aria-label={`Serveur ${server.name}`}
      role="article"
      className={cn("gap-4 transition-shadow", server.status === "running" && "border-primary/40 shadow-glow")}
    >
      <CardHeader className="flex flex-row items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-3">
          <ServerLogo server={server} />
          <CardTitle className="min-w-0 truncate" title={server.name}>
            <Link to={`/servers/${server.id}`} className="hover:text-primary hover:underline underline-offset-4">
              {server.name}
            </Link>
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
        {server.install_state === "installed" && (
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
