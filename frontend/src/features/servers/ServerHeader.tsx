import { Network } from "lucide-react";

import type { ServerItem } from "@/api/queries";
import { usePreferences } from "@/features/preferences/preferences";
import { coverSource, entryFor, useLibrary } from "@/features/servers/library/library";
import { ReliabilityStatus } from "@/features/servers/ReliabilityStatus";
import { ServerActions } from "@/features/servers/ServerActions";
import { InstallInProgress } from "@/features/servers/ServerCard";
import { ServerFold } from "@/features/servers/ServerFold";
import { ServerLogo } from "@/features/servers/ServerLogo";
import { ServerStatusBadge } from "@/features/servers/ServerStatusBadge";
import { serverFacts } from "@/features/servers/serverFacts";

/** Keep configuration separate from live readings, even when the server is offline. */
export function ServerHeader({ server }: { server: ServerItem }) {
  const { prefs } = usePreferences();
  const { cover } = entryFor(useLibrary(), server.id);
  const { software, config, activity } = serverFacts(server);
  return (
    <article aria-label={`Serveur ${server.name}`} className="rounded-xl border bg-card shadow-sm">
      <header className="relative isolate flex flex-col gap-4 rounded-t-[inherit] p-4 @min-[36rem]/server:p-6 @min-[54rem]/server:flex-row @min-[54rem]/server:items-center @min-[54rem]/server:justify-between">
        {prefs.banner && (
          <div className="pointer-events-none absolute inset-0 -z-10 overflow-hidden rounded-t-[inherit]">
            <img
              src={coverSource(cover, prefs.theme)}
              alt=""
              className="absolute inset-y-0 right-0 h-full w-[75%] object-cover object-[center_45%] opacity-25 [&[src^='/themes/']]:[image-rendering:pixelated] [mask-image:linear-gradient(to_right,transparent,black)] @min-[54rem]/server:right-[13%] @min-[54rem]/server:w-[62%] @min-[54rem]/server:opacity-90 @min-[54rem]/server:[mask-image:linear-gradient(to_right,transparent,black_38%,black_66%,transparent)]"
            />
          </div>
        )}
        <div className="flex min-w-0 items-center gap-3 @min-[54rem]/server:max-w-[50%] @min-[54rem]/server:gap-4">
          <ServerLogo server={server} className="size-12 ring-1 ring-border @min-[36rem]/server:size-14" />
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <h1 title={server.name} className="truncate font-title text-2xl font-bold @min-[36rem]/server:text-3xl">
                {server.name}
              </h1>
              <ServerStatusBadge server={server} />
            </div>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted-foreground">
              <span>{software}</span>
              <span className="inline-flex items-center gap-1.5">
                <Network className="size-3.5" aria-hidden />
                Port {server.port}
              </span>
            </div>
          </div>
        </div>
        <div className="min-w-0 @min-[54rem]/server:max-w-[50%] @min-[54rem]/server:shrink-0">
          <ServerActions server={server} toolbar />
        </div>
      </header>
      <div className="border-t">
        <ServerFold summary="Configuration du serveur">
          <dl className="grid grid-cols-2 gap-x-4 gap-y-3 px-4 py-3 @min-[36rem]/server:grid-cols-3 @min-[54rem]/server:flex @min-[54rem]/server:flex-wrap @min-[54rem]/server:gap-x-5 @min-[54rem]/server:px-6 @min-[76rem]/server:gap-x-8">
            {[...config, ...activity].map(([label, value]) => (
              <div key={label} className="flex flex-col gap-x-2 gap-y-0.5 text-sm @min-[54rem]/server:text-[0.8125rem] @min-[65rem]/server:text-sm @min-[54rem]/server:flex-row @min-[54rem]/server:items-baseline">
                <dt className="text-muted-foreground">{label}</dt>
                <dd className="font-medium tabular-nums">{value}</dd>
              </div>
            ))}
          </dl>
        </ServerFold>
      </div>
      <div className="space-y-3 px-4 pb-4 empty:hidden @min-[36rem]/server:px-6">
        <ReliabilityStatus server={server} />
        {server.install_state === "installing" && <InstallInProgress serverId={server.id} />}
      </div>
    </article>
  );
}
