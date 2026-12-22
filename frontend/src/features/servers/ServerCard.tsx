import { Archive, Clock3, Coffee, Gamepad2, Globe, MemoryStick, Network, Users } from "lucide-react";
import { Link } from "react-router";

import { isFinished, useServerInstall, type ServerItem } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { usePreferences } from "@/features/preferences/preferences";
import { Progressing } from "@/features/servers/create/InstallStep";
import { ReliabilityStatus } from "@/features/servers/ReliabilityStatus";
import { ServerActions } from "@/features/servers/ServerActions";
import { ServerLogo } from "@/features/servers/ServerLogo";
import { ServerStatusBadge } from "@/features/servers/ServerStatusBadge";
import { serverFacts } from "@/features/servers/serverFacts";
import { formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";
import { CardEditor } from "./library/CardEditor";
import { coverSource, entryFor, useLibrary } from "./library/library";

export function InstallInProgress({ serverId }: { serverId: string }) {
  const install = useServerInstall(serverId);
  if (!install.data || isFinished(install.data)) return null;
  return <Progressing job={install.data} />;
}

const icons = [MemoryStick, Users, Gamepad2, Coffee];

export function ServerCard({ server, categories }: { server: ServerItem; categories: string[] }) {
  const { prefs: { banner, theme, serverView, rememberVisits } } = usePreferences();
  const { category, cover, visited } = entryFor(useLibrary(), server.id);
  const { software, config, activity } = serverFacts(server);
  const list = serverView === "list";
  const art = banner && !list;
  const url = `/servers/${server.id}`;

  return (
    <article
      aria-label={`Serveur ${server.name}`}
      className={cn(
        "@container/tile flex min-w-0 flex-col rounded-xl border bg-card text-card-foreground shadow-sm transition-colors hover:border-primary/40",
        server.status === "running" && "border-primary/40 shadow-glow",
      )}
    >
      <div className={cn("flex flex-1 flex-col", list && "@min-[58rem]/tile:grid @min-[58rem]/tile:grid-cols-[minmax(0,1fr)_auto] @min-[58rem]/tile:items-center")}>
        <header className={cn(
          "relative isolate flex gap-3 p-4",
          list ? "flex-wrap items-center @min-[32rem]/tile:flex-nowrap" : "flex-col justify-between rounded-t-[inherit] @min-[35rem]/tile:p-6",
          art && "min-h-44 @min-[35rem]/tile:min-h-52 @min-[55rem]/tile:min-h-64",
        )}>
          {art && (
            <div className="pointer-events-none absolute inset-0 -z-10 overflow-hidden rounded-t-xl">
              <img src={coverSource(cover, theme)} alt="" className={cn(
                "size-full object-cover object-[center_45%]",
                !cover?.startsWith("data:") && "[image-rendering:pixelated]",
              )} />
              <div className="absolute inset-0 bg-linear-to-t from-card via-card/85 via-[3.25rem] to-transparent to-[8.75rem]" />
            </div>
          )}
          <div className={cn("flex items-center justify-between gap-2", list && "w-full @min-[32rem]/tile:order-last @min-[32rem]/tile:w-auto")}>
            <div className="flex min-w-0 flex-wrap items-center gap-2">
              <div className={cn(
                "flex max-w-full rounded-xl [&>*]:max-w-full [&>*]:rounded-xl [&>*]:whitespace-normal",
                art && "bg-card/90 backdrop-blur-md",
              )}>
                <ServerStatusBadge server={server} />
              </div>
              {category && (
                <span title={category} className="max-w-36 truncate rounded-full border bg-card/90 px-2 py-0.5 text-xs font-medium">{category}</span>
              )}
            </div>
            {server.install_state !== "installing" && (
              <div className={cn("relative shrink-0 rounded-lg", art && "border bg-background/85 p-0.5 backdrop-blur-md")}>
                <CardEditor server={server} categories={categories} />
              </div>
            )}
          </div>
          <div className={cn("flex min-w-0 flex-1 items-end gap-3", !list && "pt-2")}>
            <div className="flex min-w-0 items-center gap-3">
              <ServerLogo server={server} className="ring-1 ring-border" />
              <div className="min-w-0">
                <h2 className={cn("font-semibold", list ? "tracking-tight" : "font-title text-xl @min-[35rem]/tile:text-2xl @min-[55rem]/tile:text-3xl")}>
                  <Link to={url} title={server.name} className="block truncate hover:text-primary hover:underline underline-offset-4">
                    {server.name}
                  </Link>
                </h2>
                <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[0.8125rem] text-muted-foreground">
                  <span>{software}</span>
                  <span className="inline-flex items-center gap-1"><Network className="size-3.5" aria-hidden />Port {server.port}</span>
                </div>
              </div>
            </div>
          </div>
        </header>
        <div className={cn("space-y-3 px-4 pb-4 empty:hidden", !list && "flex-1 @min-[35rem]/tile:px-6 @min-[35rem]/tile:pb-6", list && "@min-[58rem]/tile:col-span-2")}>
          {!list && (
            <dl className="grid grid-cols-2 gap-4 border-t pt-4 @min-[42rem]/tile:grid-cols-4">
              {config.map(([label, value], i) => {
                const Icon = icons[i];
                return (
                  <div key={label} className="space-y-1">
                    <dt className="flex items-center gap-1.5 text-xs text-muted-foreground">
                      {Icon && <Icon aria-hidden className="size-3.5 text-primary" />}{label}
                    </dt>
                    <dd className="text-sm font-medium tabular-nums @max-[17rem]/tile:text-xs">{value}</dd>
                  </div>
                );
              })}
            </dl>
          )}
          {activity.length > 0 && (
            <dl className="flex flex-wrap gap-x-4 gap-y-1 text-xs">
              {activity.map(([label, value]) => (
                <div key={label} className="flex gap-1.5">
                  <dt className="text-muted-foreground">{label}</dt>
                  <dd className="font-medium tabular-nums">{value}</dd>
                </div>
              ))}
            </dl>
          )}
          {rememberVisits && visited > 0 && !list && (
            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <Clock3 className="size-3.5" aria-hidden />Consulté le {formatDateTime(new Date(visited))}
            </p>
          )}
          {server.open_to_friends && (
            <Link to={url} className="flex items-center gap-1.5 text-sm text-warning hover:underline">
              <Globe className="size-4" aria-hidden />Accès Internet demandé
            </Link>
          )}
          <ReliabilityStatus server={server} />
          {server.install_state === "installing" && <InstallInProgress serverId={server.id} />}
        </div>
        <footer className={cn(
          "p-4",
          list ? "pt-0 @min-[58rem]/tile:col-start-2 @min-[58rem]/tile:row-start-1 @min-[58rem]/tile:max-w-lg @min-[58rem]/tile:pt-4 @min-[58rem]/tile:pl-0"
            : "flex items-start gap-2 border-t @min-[35rem]/tile:px-6",
        )}>
          <div className="min-w-0 flex-1">
            <ServerActions server={server} />
          </div>
          {!list && server.install_state === "installed" && (
            <div className="hidden gap-2 @min-[53rem]/tile:flex">
              <Button asChild variant="outline"><Link to={url + "?onglet=joueurs"}><Users />Joueurs</Link></Button>
              <Button asChild variant="outline"><Link to={url + "?onglet=sauvegardes"}><Archive />Sauvegardes</Link></Button>
            </div>
          )}
        </footer>
      </div>
    </article>
  );
}
