import { ExternalLink, LoaderCircle, X } from "lucide-react";
import { Dialog } from "radix-ui";
import { useState, type ReactNode } from "react";

import { errorMessage } from "@/api/client";
import { useModpackVersions, type ModpackLoader, type ModpackProject, type ModpackVersion } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { PluginIcon } from "@/features/servers/plugins/PluginIcon";
import { CHANNEL_LABELS } from "@/features/servers/plugins/pluginLabels";
import { formatBytes, formatDate } from "@/lib/format";
import { SOFTWARE_LABELS } from "@/lib/labels";

const VERSIONS_SHOWN = 10;

function VersionRow({
  version,
  pending,
  disabled,
  current,
  showLoaders,
  onChoose,
}: {
  version: ModpackVersion;
  pending: boolean;
  disabled: boolean;
  current: boolean;
  showLoaders: boolean;
  onChoose: () => void;
}) {
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5 text-sm">
      <span className="font-medium">{version.name}</span>
      <Badge variant={version.channel === "release" ? "outline" : "secondary"}>{CHANNEL_LABELS[version.channel]}</Badge>
      {showLoaders && (
        <span className="text-muted-foreground">
          {version.loaders.map((loader) => SOFTWARE_LABELS[loader]).join(", ")}
        </span>
      )}
      <span className="text-muted-foreground">Minecraft {version.game_versions.join(", ") || "?"}</span>
      <span className="text-muted-foreground tabular-nums">{formatDate(new Date(version.published))}</span>
      {version.size_bytes !== null && (
        <span className="text-muted-foreground tabular-nums">{formatBytes(version.size_bytes)}</span>
      )}
      <span className="ml-auto">
        {current ? (
          <Badge variant="secondary">Version actuelle</Badge>
        ) : version.installable ? (
          <Button
            type="button"
            size="sm"
            disabled={disabled}
            aria-label={`Choisir la version ${version.name}`}
            onClick={onChoose}
          >
            {pending && <LoaderCircle className="animate-spin" aria-hidden />}
            {pending ? "Vérification…" : "Choisir"}
          </Button>
        ) : (
          <span className="text-xs text-muted-foreground">Pas de fichier vérifiable</span>
        )}
      </span>
    </li>
  );
}

interface ModpackVersionsDialogProps {
  project: Pick<ModpackProject, "project_id" | "name" | "icon_url" | "page_url">;
  /** Replaces the default text under the title. */
  description?: ReactNode;
  /** Only this loader's versions (a server's update); every loader's otherwise, each one named. */
  loader?: ModpackLoader | undefined;
  /** The version the server already has: shown, not offered. */
  currentVersion?: string | null | undefined;
  /** The version being downloaded and checked, if any. */
  pendingVersion: string | null;
  error: unknown;
  onChoose: (version: ModpackVersion) => void;
  onClose: () => void;
}

/** A modpack's versions on Modrinth (Fabric, NeoForge, Forge), the newest first; one is chosen. */
export function ModpackVersionsDialog({
  project,
  loader,
  description,
  currentVersion,
  pendingVersion,
  error,
  onChoose,
  onClose,
}: ModpackVersionsDialogProps) {
  const versions = useModpackVersions(project.project_id, loader ?? null);
  // No Radix trigger here: give the focus back to what had it, if still there.
  const [returnTo] = useState(() => document.activeElement);
  const items = versions.data?.items ?? [];

  let body;
  if (versions.isPending) {
    body = (
      <div className="space-y-2" aria-busy="true" aria-label="Chargement des versions">
        <Skeleton className="h-9 w-full" />
        <Skeleton className="h-9 w-full" />
      </div>
    );
  } else if (!versions.data) {
    body = (
      <p className="text-sm text-destructive" role="alert">
        {errorMessage(versions.error)}
      </p>
    );
  } else if (items.length === 0) {
    body = (
      <p className="text-sm text-muted-foreground">
        {loader
          ? `Ce modpack n'a pas de version ${SOFTWARE_LABELS[loader]}.`
          : "Ce modpack n'a pas de version Fabric, NeoForge ni Forge."}
      </p>
    );
  } else {
    body = (
      <div className="space-y-2">
        <ul className="divide-y" aria-label={`Versions de ${project.name}`}>
          {items.slice(0, VERSIONS_SHOWN).map((version) => (
            <VersionRow
              key={version.version_id}
              version={version}
              pending={pendingVersion === version.version_id}
              disabled={pendingVersion !== null}
              current={version.version_id === currentVersion}
              showLoaders={!loader}
              onChoose={() => {
                onChoose(version);
              }}
            />
          ))}
        </ul>
        {items.length > VERSIONS_SHOWN && (
          <p className="text-xs text-muted-foreground">
            {String(items.length - VERSIONS_SHOWN)} versions plus anciennes ne sont pas affichées.
          </p>
        )}
      </div>
    );
  }

  return (
    <Dialog.Root
      open
      onOpenChange={(open) => {
        if (!open && pendingVersion === null) onClose();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[2px] data-[state=open]:motion-safe:animate-in data-[state=open]:motion-safe:fade-in-0" />
        <Dialog.Content
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            if (returnTo instanceof HTMLElement && returnTo.isConnected) returnTo.focus();
          }}
          className="fixed top-1/2 left-1/2 z-50 flex max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-xl -translate-x-1/2 -translate-y-1/2 flex-col gap-4 overflow-y-auto rounded-xl border bg-card p-5 text-card-foreground shadow-2xl outline-none data-[state=open]:motion-safe:animate-in data-[state=open]:motion-safe:zoom-in-95"
        >
          <div className="flex items-start gap-3">
            <PluginIcon name={project.name} url={project.icon_url} />
            <div className="min-w-0 flex-1">
              <Dialog.Title className="truncate text-base font-semibold">Versions de {project.name}</Dialog.Title>
              <Dialog.Description className="text-sm text-muted-foreground">
                {description ??
                  "Les plus récentes d'abord. Le serveur prendra la version de Minecraft du modpack ; son fichier est vérifié par son empreinte avant d'être lu."}
              </Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <Button type="button" variant="ghost" size="icon" aria-label="Fermer" disabled={pendingVersion !== null}>
                <X />
              </Button>
            </Dialog.Close>
          </div>
          <a
            href={project.page_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex w-fit items-center gap-1 text-sm text-primary underline-offset-4 hover:underline"
          >
            Page sur Modrinth <ExternalLink className="size-3.5" aria-hidden />
          </a>
          {body}
          {error !== null && <ErrorState title="Ce modpack ne peut pas être utilisé" error={error} />}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
