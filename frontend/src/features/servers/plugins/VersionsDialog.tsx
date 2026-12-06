import { Download, ExternalLink, X } from "lucide-react";
import { Dialog } from "radix-ui";
import { useState } from "react";

import { errorMessage } from "@/api/client";
import { usePluginVersions, type CatalogEntry, type CatalogProject, type PluginVersion } from "@/api/queries";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { Addon } from "@/features/servers/plugins/addons";
import { PluginIcon } from "@/features/servers/plugins/PluginIcon";
import { CHANNEL_LABELS, SOURCE_LABELS, formatDownloads } from "@/features/servers/plugins/pluginLabels";
import { formatBytes, formatDate } from "@/lib/format";

const VERSIONS_SHOWN = 8;

function VersionRow({
  version,
  disabled,
  onInstall,
}: {
  version: PluginVersion;
  disabled: boolean;
  onInstall: () => void;
}) {
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5 text-sm">
      <span className="font-medium">{version.name}</span>
      <Badge variant={version.channel === "release" ? "outline" : "secondary"}>{CHANNEL_LABELS[version.channel]}</Badge>
      <span className="text-muted-foreground tabular-nums">{formatDate(new Date(version.published))}</span>
      {version.file && <span className="text-muted-foreground tabular-nums">{formatBytes(version.file.size)}</span>}
      {version.dependencies.length > 0 && (
        <span className="basis-full text-xs text-muted-foreground sm:basis-auto">
          Demande : {version.dependencies.map((item) => item.name).join(", ")}
        </span>
      )}
      <span className="ml-auto">
        {version.file ? (
          <Button
            type="button"
            size="sm"
            disabled={disabled}
            aria-label={`Installer la version ${version.name}`}
            onClick={onInstall}
          >
            <Download />
            Installer
          </Button>
        ) : (
          <span className="flex items-center gap-2 text-xs text-muted-foreground">
            Hébergée ailleurs, non vérifiable
            {version.external_url && (
              <a
                href={version.external_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-primary underline-offset-4 hover:underline"
              >
                Ouvrir <ExternalLink className="size-3" aria-hidden />
              </a>
            )}
          </span>
        )}
      </span>
    </li>
  );
}

function VersionList({
  addon,
  serverId,
  project,
  installed,
  pending,
  onInstall,
}: {
  addon: Addon;
  serverId: string;
  project: CatalogProject;
  installed: boolean;
  pending: boolean;
  onInstall: (version: PluginVersion) => void;
}) {
  const versions = usePluginVersions(serverId, project, addon.kind);
  if (versions.isPending) {
    return (
      <div className="space-y-2" aria-busy="true" aria-label="Chargement des versions">
        <Skeleton className="h-9 w-full" />
        <Skeleton className="h-9 w-full" />
      </div>
    );
  }
  if (!versions.data) {
    return (
      <p className="text-sm text-destructive" role="alert">
        {errorMessage(versions.error)}
      </p>
    );
  }
  const items = versions.data.items;
  if (items.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        Aucune version pour {addon.softwareLabel} {versions.data.minecraft_version} dans{" "}
        {SOURCE_LABELS[project.source]}.
      </p>
    );
  }
  return (
    <div className="space-y-2">
      {installed && <p className="text-sm text-muted-foreground">Déjà installé : mettez-le à jour depuis l'onglet Installés.</p>}
      <ul className="divide-y" aria-label={`Versions de ${project.name}`}>
        {items.slice(0, VERSIONS_SHOWN).map((version) => (
          <VersionRow
            key={version.version_id}
            version={version}
            disabled={pending || installed}
            onInstall={() => {
              onInstall(version);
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

interface VersionsDialogProps {
  addon: Addon;
  serverId: string;
  entry: CatalogEntry;
  installed: boolean;
  pending: boolean;
  onInstall: (project: CatalogProject, version: PluginVersion) => void;
  onClose: () => void;
}

/** A catalogue plugin's (or mod's) versions for this server, from the source the user picks. */
export function VersionsDialog({ addon, serverId, entry, installed, pending, onInstall, onClose }: VersionsDialogProps) {
  const [chosen, setChosen] = useState(0);
  // No Radix trigger here: give the focus back to what had it, if still there.
  const [returnTo] = useState(() => document.activeElement);
  const project = entry.projects[chosen] ?? entry.projects[0];
  if (!project) return null;
  return (
    <Dialog.Root
      open
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[2px] data-[state=open]:motion-safe:animate-in data-[state=open]:motion-safe:fade-in-0" />
        <Dialog.Content
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            if (returnTo instanceof HTMLElement && returnTo.isConnected) returnTo.focus();
          }}
          className="fixed top-1/2 left-1/2 z-50 flex max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-xl -translate-x-1/2 -translate-y-1/2 flex-col gap-4 overflow-y-auto rounded-xl border bg-card p-5 text-card-foreground shadow-2xl outline-none data-[state=open]:motion-safe:animate-in data-[state=open]:motion-safe:zoom-in-95">
          <div className="flex items-start gap-3">
            <PluginIcon name={entry.name} url={entry.icon_url} />
            <div className="min-w-0 flex-1">
              <Dialog.Title className="truncate text-base font-semibold">Versions de {entry.name}</Dialog.Title>
              <Dialog.Description className="text-sm text-muted-foreground">
                Compatibles avec ce serveur, les plus récentes d'abord. Chaque fichier est vérifié par son empreinte
                avant d'être installé.
              </Dialog.Description>
            </div>
            <Dialog.Close asChild>
              <Button type="button" variant="ghost" size="icon" aria-label="Fermer">
                <X />
              </Button>
            </Dialog.Close>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {entry.projects.length > 1 && (
              <div className="flex gap-1" role="group" aria-label="Source des versions">
                {entry.projects.map((item, index) => (
                  <Button
                    key={item.source}
                    type="button"
                    size="sm"
                    variant={index === chosen ? "secondary" : "ghost"}
                    aria-pressed={index === chosen}
                    onClick={() => {
                      setChosen(index);
                    }}
                  >
                    {SOURCE_LABELS[item.source]}
                    <span className="text-xs text-muted-foreground">{formatDownloads(item.downloads)}</span>
                  </Button>
                ))}
              </div>
            )}
            <a
              href={project.page_url}
              target="_blank"
              rel="noopener noreferrer"
              className="ml-auto inline-flex items-center gap-1 text-sm text-primary underline-offset-4 hover:underline"
            >
              Page sur {SOURCE_LABELS[project.source]} <ExternalLink className="size-3.5" aria-hidden />
            </a>
          </div>
          {entry.players_need && (
            <p className="text-sm text-warning">
              Chaque joueur doit aussi installer ce mod dans son propre jeu pour se connecter.
            </p>
          )}
          <VersionList
            key={project.source}
            addon={addon}
            serverId={serverId}
            project={project}
            installed={installed}
            pending={pending}
            onInstall={(version) => {
              onInstall(project, version);
            }}
          />
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
