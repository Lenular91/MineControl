import { ArrowUpCircle, Puzzle, Power, PowerOff, Trash2, TriangleAlert } from "lucide-react";

import { codeMessage } from "@/api/client";
import type { PluginItem, PluginUpdate } from "@/api/queries";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { EmptyState } from "@/components/states/EmptyState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CHANNEL_LABELS, SOURCE_LABELS, pluginWarnings } from "@/features/servers/plugins/pluginLabels";
import { formatBytes } from "@/lib/format";

export type PluginAction = { kind: "delete"; fileName: string } | null;

function DeletePanel({
  plugin,
  pending,
  failure,
  onDelete,
  onCancel,
}: {
  plugin: PluginItem;
  pending: boolean;
  failure: unknown;
  onDelete: () => void;
  onCancel: () => void;
}) {
  return (
    <ConfirmDialog
      title={`Confirmer la suppression de ${plugin.file_name}`}
      confirmLabel="Supprimer"
      pending={pending}
      failure={failure ? { title: "Suppression impossible", error: failure } : null}
      onConfirm={onDelete}
      onCancel={onCancel}
    >
      <p>
        Supprimer « {plugin.file_name} » ? Son dossier de réglages reste dans plugins/. Le fichier ne pourra pas être
        récupéré, sauf depuis une sauvegarde.
      </p>
    </ConfirmDialog>
  );
}

function UpdateLine({
  update,
  pending,
  onUpdate,
}: {
  update: PluginUpdate;
  pending: boolean;
  onUpdate: (versionId: string) => void;
}) {
  if (update.error_code) {
    return (
      <p className="text-xs text-muted-foreground">
        Mises à jour non vérifiées : {codeMessage(update.error_code, "la source n'a pas répondu.")}
      </p>
    );
  }
  const latest = update.latest;
  if (!latest) return null;
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-md border border-primary/40 bg-primary/10 px-3 py-2 text-sm">
      <ArrowUpCircle className="size-4 text-primary" aria-hidden />
      <span>
        Version {latest.name} disponible ({CHANNEL_LABELS[latest.channel]}), installée : {update.current_version_name}
      </span>
      <Button
        type="button"
        size="sm"
        className="ml-auto"
        disabled={pending}
        aria-label={`Mettre à jour ${update.project_name} vers ${latest.name}`}
        onClick={() => {
          onUpdate(latest.version_id);
        }}
      >
        Mettre à jour
      </Button>
    </div>
  );
}

interface InstalledPluginsProps {
  plugins: PluginItem[];
  updates: Map<string, PluginUpdate>;
  action: PluginAction;
  pending: boolean;
  /** Why the last action failed: shown in its confirmation. */
  failure: unknown;
  onAction: (action: PluginAction) => void;
  onToggle: (plugin: PluginItem) => void;
  onDelete: (plugin: PluginItem) => void;
  onUpdate: (plugin: PluginItem, versionId: string) => void;
}

/** The jars in plugins/: what they are, where they come from, and what is wrong with them. */
export function InstalledPlugins({
  plugins,
  updates,
  action,
  pending,
  failure,
  onAction,
  onToggle,
  onDelete,
  onUpdate,
}: InstalledPluginsProps) {
  if (plugins.length === 0) {
    return (
      <EmptyState icon={Puzzle} title="Aucun plugin">
        Cherchez-en un dans le catalogue, ou envoyez un .jar dans le dossier plugins depuis la section Fichiers.
      </EmptyState>
    );
  }
  return (
    <ul className="divide-y rounded-md border" aria-label="Plugins installés">
      {plugins.map((plugin) => {
        const title = plugin.name ?? plugin.file_name;
        const warnings = pluginWarnings(plugin);
        const update = updates.get(plugin.file_name);
        const deleting = action?.kind === "delete" && action.fileName === plugin.file_name;
        return (
          <li key={plugin.file_name} className="space-y-2 p-3" aria-label={title}>
            <div className="flex flex-wrap items-start gap-3">
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={plugin.enabled ? "font-medium" : "font-medium text-muted-foreground"}>{title}</span>
                  {plugin.version && <span className="text-sm text-muted-foreground">{plugin.version}</span>}
                  {plugin.origin ? (
                    <Badge variant="outline">{SOURCE_LABELS[plugin.origin.source]}</Badge>
                  ) : (
                    <Badge variant="outline" className="text-muted-foreground">
                      Ajouté à la main
                    </Badge>
                  )}
                  {!plugin.enabled && <Badge variant="secondary">Désactivé</Badge>}
                </div>
                <p className="truncate text-xs text-muted-foreground" title={plugin.file_name}>
                  {plugin.file_name} · {formatBytes(plugin.size)}
                  {plugin.authors.length > 0 && ` · ${plugin.authors.slice(0, 3).join(", ")}`}
                </p>
                {plugin.description && <p className="line-clamp-2 text-sm text-muted-foreground">{plugin.description}</p>}
              </div>
              <div className="flex shrink-0 gap-1">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={pending}
                  aria-label={`${plugin.enabled ? "Désactiver" : "Activer"} ${plugin.file_name}`}
                  onClick={() => {
                    onToggle(plugin);
                  }}
                >
                  {plugin.enabled ? <PowerOff /> : <Power />}
                  {plugin.enabled ? "Désactiver" : "Activer"}
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="text-destructive hover:text-destructive"
                  disabled={pending}
                  aria-label={`Supprimer ${plugin.file_name}`}
                  onClick={() => {
                    onAction({ kind: "delete", fileName: plugin.file_name });
                  }}
                >
                  <Trash2 />
                </Button>
              </div>
            </div>
            {warnings.length > 0 && (
              <ul className="space-y-1 text-sm text-warning">
                {warnings.map((warning) => (
                  <li key={warning} className="flex items-start gap-2">
                    <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
                    {warning}
                  </li>
                ))}
              </ul>
            )}
            {update && (
              <UpdateLine
                update={update}
                pending={pending}
                onUpdate={(versionId) => {
                  onUpdate(plugin, versionId);
                }}
              />
            )}
            {deleting && (
              <DeletePanel
                plugin={plugin}
                pending={pending}
                failure={failure}
                onDelete={() => {
                  onDelete(plugin);
                }}
                onCancel={() => {
                  onAction(null);
                }}
              />
            )}
          </li>
        );
      })}
    </ul>
  );
}
