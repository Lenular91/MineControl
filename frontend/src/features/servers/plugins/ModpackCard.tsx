import { useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ExternalLink, Package, RefreshCw, Share2, TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";

import { codeMessage } from "@/api/client";
import {
  discardModpack,
  isFinished,
  useDownloadModpack,
  usePlanModpackUpdate,
  useServerInstall,
  useServerModpack,
  useUpdateServerModpack,
  type ModpackPreview,
  type ServerItem,
  type ServerModpack,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Notice } from "@/components/states/Notice";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progressing } from "@/features/servers/create/InstallStep";
import { ModpackImport } from "@/features/servers/create/modpack/ModpackImport";
import { ModpackVersionsDialog } from "@/features/servers/create/modpack/ModpackVersionsDialog";
import { ModpackUpdateDialog } from "@/features/servers/plugins/ModpackUpdateDialog";
import { SOFTWARE_LABELS } from "@/lib/labels";

function Facts({ server, modpack }: { server: ServerItem; modpack: ServerModpack }) {
  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-medium">{modpack.name}</span>
        <Badge variant="secondary">{modpack.version}</Badge>
        {modpack.origin === "file" && (
          <Badge variant="outline" className="text-muted-foreground">
            Importé depuis un fichier
          </Badge>
        )}
      </div>
      <p className="text-sm text-muted-foreground">
        Minecraft {modpack.minecraft_version} · {SOFTWARE_LABELS[server.software]} {modpack.loader_version} · {String(modpack.files)}{" "}
        fichier{modpack.files > 1 ? "s" : ""} téléchargé{modpack.files > 1 ? "s" : ""}
        {modpack.overrides > 0 && `, ${String(modpack.overrides)} fourni${modpack.overrides > 1 ? "s" : ""} par le pack`}
      </p>
      {(modpack.page_url ?? modpack.version_url) && (
        <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
          {modpack.page_url && (
            <a
              href={modpack.page_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-primary underline-offset-4 hover:underline"
            >
              Page sur Modrinth <ExternalLink className="size-3.5" aria-hidden />
            </a>
          )}
          {modpack.version_url && (
            <a
              href={modpack.version_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-primary underline-offset-4 hover:underline"
            >
              Cette version <ExternalLink className="size-3.5" aria-hidden />
            </a>
          )}
        </div>
      )}
    </div>
  );
}

function PlayersPack({ onShare }: { onShare: (() => void) | undefined }) {
  return (
    <section aria-label="Pack des joueurs" className="space-y-2 rounded-lg border p-3">
      <p className="text-sm font-medium">Pour les joueurs</p>
      <p className="text-sm text-muted-foreground">
        Les joueurs ont besoin des mêmes mods que le serveur, y compris ceux ajoutés depuis la création : préparez un
        pack pour leur launcher ou un dossier de mods à jour.
      </p>
      {onShare && (
        <Button type="button" variant="outline" size="sm" onClick={onShare}>
          <Share2 />
          Préparer les mods des joueurs
        </Button>
      )}
    </section>
  );
}

/** The pack a Fabric, NeoForge or Forge server was made from: what it is, the players' copy, and its update. */
export function ModpackCard({ server, onShare }: { server: ServerItem; onShare?: (() => void) | undefined }) {
  const modpack = useServerModpack(server.id);
  if (modpack.isPending || modpack.data === null) return null;
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Package className="size-4 text-primary" aria-hidden />
          Modpack
        </CardTitle>
        <CardDescription>
          Ce serveur a été créé depuis un modpack : ses mods et ses réglages se mettent à jour avec lui.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {modpack.data ? (
          <ModpackDetails server={server} modpack={modpack.data} onShare={onShare} />
        ) : (
          <ErrorState
            title="Impossible de charger le modpack"
            error={modpack.error}
            onRetry={() => void modpack.refetch()}
          />
        )}
      </CardContent>
    </Card>
  );
}

function ModpackDetails({
  server,
  modpack,
  onShare,
}: {
  server: ServerItem;
  modpack: ServerModpack;
  onShare: (() => void) | undefined;
}) {
  const queryClient = useQueryClient();
  const install = useServerInstall(server.id);
  const download = useDownloadModpack();
  const plan = usePlanModpackUpdate(server.id);
  const update = useUpdateServerModpack(server.id);
  const [choosing, setChoosing] = useState(false);
  const [preview, setPreview] = useState<ModpackPreview | null>(null);
  const [started, setStarted] = useState(false);
  const job = install.data;
  const running = job !== undefined && !isFinished(job);

  // Once the update ends, the pack and the mods shown are the new ones.
  const phase = job?.phase;
  useEffect(() => {
    if (!started || phase === undefined || !isFinished({ phase })) return;
    void queryClient.invalidateQueries({ queryKey: ["server-modpack", server.id] });
    void queryClient.invalidateQueries({ queryKey: ["server-mods", server.id] });
  }, [started, phase, queryClient, server.id]);

  const received = (next: ModpackPreview) => {
    setChoosing(false);
    setPreview(next);
    update.reset();
    plan.mutate(next.upload_id);
  };

  const close = () => {
    if (preview) discardModpack(preview.upload_id);
    setPreview(null);
    plan.reset();
  };

  let updateArea;
  if (!modpack.installed) {
    updateArea = <Notice>Le modpack sera appliqué à la fin de l'installation du serveur.</Notice>;
  } else if (running) {
    updateArea = <Progressing job={job} />;
  } else {
    updateArea = (
      <div className="space-y-3">
        {started && job?.phase === "done" && (
          <p className="flex items-center gap-2 text-sm" role="status">
            <CheckCircle2 className="size-4 text-primary" aria-hidden />
            Modpack mis à jour. Donnez la nouvelle version du pack aux joueurs.
          </p>
        )}
        {started && job && (job.phase === "failed" || job.phase === "cancelled") && (
          <p role="alert" className="flex items-start gap-2 text-sm text-destructive">
            <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
            <span>
              {job.phase === "cancelled"
                ? "La mise à jour a été interrompue."
                : `Échec de la mise à jour : ${codeMessage(job.error_code ?? "update_failed", job.error_message ?? "erreur inconnue.")}`}
            </span>
          </p>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={server.status !== "stopped" || choosing}
            onClick={() => {
              download.reset();
              setChoosing(true);
            }}
          >
            <RefreshCw />
            Mettre à jour le modpack…
          </Button>
          {server.status !== "stopped" && (
            <span className="text-sm text-muted-foreground">Arrêtez le serveur pour mettre à jour le modpack.</span>
          )}
        </div>
        {choosing && modpack.origin === "file" && (
          <div className="space-y-2">
            <ModpackImport onChosen={received} />
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => {
                setChoosing(false);
              }}
            >
              Annuler
            </Button>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <Facts server={server} modpack={modpack} />
      <PlayersPack onShare={onShare} />
      {updateArea}
      {choosing && modpack.origin === "modrinth" && modpack.project_id && (
        <ModpackVersionsDialog
          project={{ project_id: modpack.project_id, name: modpack.name, icon_url: null, page_url: modpack.page_url ?? "" }}
          loader={server.software === "paper" || server.software === "vanilla" ? undefined : server.software}
          description="Les plus récentes d'abord. Choisissez la version vers laquelle mettre à jour ; rien n'est changé avant votre accord."
          currentVersion={modpack.version_id}
          pendingVersion={download.isPending ? download.variables.versionId : null}
          error={download.error}
          onChoose={(version) => {
            download.mutate({ projectId: version.project_id, versionId: version.version_id }, { onSuccess: received });
          }}
          onClose={() => {
            setChoosing(false);
          }}
        />
      )}
      {preview && (
        <ModpackUpdateDialog
          name={modpack.name}
          software={server.software}
          plan={plan.data}
          planError={plan.error}
          starting={update.isPending}
          startError={update.error}
          onConfirm={() => {
            update.mutate(preview.upload_id, {
              onSuccess: () => {
                setStarted(true);
                setPreview(null); // the update job owns the received pack now
                plan.reset();
              },
            });
          }}
          onClose={close}
        />
      )}
    </div>
  );
}
