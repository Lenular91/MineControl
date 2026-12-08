import { ExternalLink, Package, RotateCcw } from "lucide-react";

import { useCatalogVersion, type ModpackPreview } from "@/api/queries";
import { Notice } from "@/components/states/Notice";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { JavaStatus } from "@/features/servers/create/JavaStatus";
import { javaNeededToInstall } from "@/features/servers/create/form";
import { formatBytes } from "@/lib/format";
import { SOFTWARE_LABELS } from "@/lib/labels";

/** What the chosen pack holds, before anything is created. */
export function ModpackSummary({ preview, onChange }: { preview: ModpackPreview; onChange: () => void }) {
  const detail = useCatalogVersion(preview.minecraft_version);
  const rows: [string, string][] = [
    ["Minecraft", preview.minecraft_version],
    ["Loader", `${SOFTWARE_LABELS[preview.loader]} ${preview.loader_version}`],
    ["Mods et fichiers téléchargés", `${String(preview.files)} (${formatBytes(preview.download_bytes)})`],
    ["Réglages du pack", `${String(preview.overrides)} fichier${preview.overrides > 1 ? "s" : ""}`],
  ];
  const page = preview.project_id ? `https://modrinth.com/modpack/${encodeURIComponent(preview.project_id)}` : null;
  return (
    <div className="space-y-5">
      <div className="flex items-start gap-3 rounded-lg border bg-background/40 p-4">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-accent text-primary" aria-hidden>
          <Package className="size-5" />
        </span>
        <div className="min-w-0 flex-1 space-y-1">
          <h3 className="font-semibold">
            {preview.name} <span className="font-normal text-muted-foreground">{preview.version}</span>
          </h3>
          {preview.summary && <p className="text-sm text-muted-foreground">{preview.summary}</p>}
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
            <span className="truncate">{preview.file_name}</span>
            {page && (
              <a
                href={page}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-primary underline-offset-4 hover:underline"
              >
                Modrinth <ExternalLink className="size-3" aria-hidden />
              </a>
            )}
          </p>
        </div>
        <Button type="button" variant="ghost" size="sm" onClick={onChange}>
          <RotateCcw />
          Changer
        </Button>
      </div>

      <dl className="grid gap-2 text-sm" aria-label="Contenu du modpack">
        {rows.map(([label, value]) => (
          <div key={label} className="flex justify-between gap-4">
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="text-right font-medium tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>

      {preview.client_only > 0 && (
        <p className="text-sm text-muted-foreground">
          {preview.client_only} mod{preview.client_only > 1 ? "s" : ""} du pack ne serv
          {preview.client_only > 1 ? "ent" : "t"} qu'au jeu des joueurs : {preview.client_only > 1 ? "ils ne seront" : "il ne sera"}{" "}
          pas installé{preview.client_only > 1 ? "s" : ""} sur le serveur.
        </p>
      )}
      {preview.protected.length > 0 && (
        <Notice tone="warning">
          Le pack voulait écrire des fichiers que MineControl gère lui-même, ils seront ignorés :{" "}
          {preview.protected.join(", ")}.
        </Notice>
      )}
      <Notice>
        Les joueurs devront installer ce même modpack, dans la même version, pour rejoindre le serveur : vous pourrez le
        leur donner depuis l'onglet Mods.
      </Notice>

      {detail.data ? (
        <JavaStatus
          java={detail.data.java}
          installerOf={javaNeededToInstall(preview.loader) ? SOFTWARE_LABELS[preview.loader] : undefined}
        />
      ) : detail.isPending ? (
        <Skeleton className="h-10" aria-label="Chargement" />
      ) : null}
    </div>
  );
}
