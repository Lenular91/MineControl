import { Download, FileArchive, Package, Share2 } from "lucide-react";
import { useState } from "react";

import { ApiError } from "@/api/client";
import {
  shareFileUrl,
  useModShare,
  useShareJob,
  useStartShare,
  type ServerItem,
  type ShareFormat,
  type ShareItem,
  type ShareJob,
  type ShareView,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Notice } from "@/components/states/Notice";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { PlayersBadge } from "@/features/servers/plugins/PlayersBadge";
import { formatBytes } from "@/lib/format";
import { SOFTWARE_LABELS } from "@/lib/labels";

/** Discord refuses larger files without a subscription. */
const DISCORD_LIMIT = 10 * 1024 * 1024;
/** The .mrpack's own index, roughly. */
const INDEX_BYTES = 4 * 1024;

const FORMATS: { format: ShareFormat; title: string; help: string; icon: typeof Package }[] = [
  {
    format: "mrpack",
    title: "Pack pour launcher (.mrpack)",
    help: "À importer dans Modrinth App, Prism Launcher… : le bon loader et les mods s'installent seuls.",
    icon: Package,
  },
  {
    format: "zip",
    title: "Mods pour Minecraft officiel (.zip)",
    help: "Pour le launcher officiel : le fichier LISEZMOI.txt explique quel loader installer et où copier les mods.",
    icon: FileArchive,
  },
];

function fileSize(format: ShareFormat, items: ShareItem[], view: ShareView): number {
  const joined = format === "mrpack" ? items.filter((item) => item.source === "by_hand") : items;
  return joined.reduce((total, item) => total + item.size, view.overrides_bytes) + (format === "mrpack" ? INDEX_BYTES : 0);
}

function ModRow({ item, checked, onToggle }: { item: ShareItem; checked: boolean; onToggle: (on: boolean) => void }) {
  if (item.side === "server_only") {
    return (
      <li className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2 text-sm text-muted-foreground">
        <span className="min-w-0 truncate">{item.name}</span>
        <span className="text-xs">Serveur seulement (non inclus)</span>
      </li>
    );
  }
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2 text-sm">
      <label className="flex min-w-0 items-center gap-2">
        <input
          type="checkbox"
          className="size-4 accent-primary-strong"
          checked={checked}
          disabled={item.locked}
          onChange={(event) => {
            onToggle(event.target.checked);
          }}
          aria-label={item.name}
        />
        <span className="min-w-0 truncate font-medium">{item.name}</span>
      </label>
      <PlayersBadge side={item.side} />
      {item.source === "by_hand" && (
        <span className="text-xs text-muted-foreground">Ajouté à la main : joint au fichier ({formatBytes(item.size)})</span>
      )}
      {item.source === "pack" && <span className="text-xs text-muted-foreground">Du modpack, réservé aux joueurs</span>}
    </li>
  );
}

function JobStatus({ serverId, job }: { serverId: string; job: ShareJob }) {
  if (job.phase === "preparing") {
    const percent = job.total_bytes > 0 ? Math.round((job.done_bytes / job.total_bytes) * 100) : 0;
    return (
      <div className="space-y-2" role="status">
        <div className="flex justify-between gap-2 text-sm">
          <span className="font-medium">Préparation du fichier…</span>
          {job.total_bytes > 0 && (
            <span className="text-muted-foreground tabular-nums">
              {formatBytes(job.done_bytes)} / {formatBytes(job.total_bytes)}
            </span>
          )}
        </div>
        <Progress value={percent} aria-label="Préparation du fichier" />
      </div>
    );
  }
  if (job.phase === "failed") {
    const error = new ApiError(0, job.error_code ?? "share_failed", job.error_message ?? "");
    return <ErrorState title="Préparation impossible" error={error} />;
  }
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2" role="status">
      <Button asChild size="sm">
        <a href={shareFileUrl(serverId)} download>
          <Download />
          Télécharger {job.file_name}
        </a>
      </Button>
      <span className="text-sm text-muted-foreground">Envoyez-le à vos amis. Il reste disponible 24 heures.</span>
    </div>
  );
}

function ShareContent({ server, view }: { server: ServerItem; view: ShareView }) {
  const [excluded, setExcluded] = useState<Set<string>>(new Set());
  const current = useShareJob(server.id);
  const start = useStartShare(server.id);
  const job = current.data ?? null;
  const preparing = job?.phase === "preparing";
  const chosen = view.items.filter((item) => item.included && !excluded.has(item.file_name));
  const empty = chosen.length === 0 && view.overrides_bytes === 0;

  return (
    <>
      {!view.modrinth_reachable && (
        <Notice tone="warning">
          Modrinth ne répond pas : vérifiez la liste, rien n'a été retiré automatiquement. Les mods sont joints tels
          quels.
        </Notice>
      )}
      <ul aria-label="Mods des joueurs" className="divide-y">
        {view.items.map((item) => (
          <ModRow
            key={item.file_name}
            item={item}
            checked={item.included && !excluded.has(item.file_name)}
            onToggle={(on) => {
              setExcluded((before) => {
                const next = new Set(before);
                if (on) next.delete(item.file_name);
                else next.add(item.file_name);
                return next;
              });
            }}
          />
        ))}
      </ul>
      {empty ? (
        <p className="text-sm text-muted-foreground" role="status">
          Les joueurs n'ont rien à installer.
        </p>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {FORMATS.map(({ format, title, help, icon: Icon }) => {
            const size = fileSize(format, chosen, view);
            return (
              <div key={format} className="space-y-2 rounded-md border p-3">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="w-full justify-start"
                  disabled={preparing || start.isPending}
                  onClick={() => {
                    start.mutate({ format, excluded: [...excluded] });
                  }}
                >
                  <Icon />
                  {title} · {formatBytes(size)}
                </Button>
                <p className="text-xs text-muted-foreground">{help}</p>
                {size > DISCORD_LIMIT && (
                  <p className="text-xs text-warning">
                    Plus de 10 Mo : Discord le refusera. Passez par un site d'envoi de gros fichiers (WeTransfer,
                    Swisstransfer…).
                  </p>
                )}
              </div>
            );
          })}
        </div>
      )}
      {start.isError && <ErrorState title="Préparation impossible" error={start.error} />}
      {job && <JobStatus serverId={server.id} job={job} />}
    </>
  );
}

/** The mods a modded server's players need, as a .mrpack or a .zip to send them (ADR 0037). */
export function ShareModsDialog({ server, onClose }: { server: ServerItem; onClose: () => void }) {
  const view = useModShare(server.id);
  const loader = SOFTWARE_LABELS[server.software];

  return (
    <div role="group" aria-label="Partager les mods avec les joueurs" className="space-y-3 rounded-md border p-3">
      <div className="flex items-start gap-2">
        <Share2 className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />
        <div className="min-w-0 flex-1 space-y-1">
          <p className="text-sm font-medium">Partager les mods avec les joueurs</p>
          {view.data && (
            <p className="text-sm text-muted-foreground">
              Minecraft {view.data.minecraft} · {loader} {view.data.loader_version}
            </p>
          )}
        </div>
        <Button type="button" variant="ghost" size="sm" onClick={onClose}>
          Fermer
        </Button>
      </div>
      {view.isPending ? (
        <div className="space-y-2" aria-busy="true" aria-label="Chargement">
          <Skeleton className="h-8 w-full" />
          <Skeleton className="h-8 w-full" />
        </div>
      ) : view.data ? (
        <ShareContent server={server} view={view.data} />
      ) : (
        <ErrorState title="Impossible de lister les mods" error={view.error} onRetry={() => void view.refetch()} />
      )}
    </div>
  );
}
