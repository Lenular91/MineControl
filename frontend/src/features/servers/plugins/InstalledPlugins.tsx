import { ArrowUpCircle, Puzzle, Power, PowerOff, Search, Trash2, TriangleAlert } from "lucide-react";
import { useId, useState } from "react";

import { codeMessage } from "@/api/client";
import type { PlayersSide, PluginItem, PluginUpdate } from "@/api/queries";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { EmptyState } from "@/components/states/EmptyState";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { FilterChip } from "@/features/servers/plugins/FilterChip";
import { PlayersBadge } from "@/features/servers/plugins/PlayersBadge";
import type { Addon } from "@/features/servers/plugins/addons";
import { CHANNEL_LABELS, SOURCE_LABELS, pluginWarnings } from "@/features/servers/plugins/pluginLabels";
import { formatBytes } from "@/lib/format";

export type PluginAction = { kind: "delete"; fileName: string } | null;

type Filter = "all" | "enabled" | "disabled" | "updates" | "problems";

const FILTER_LABELS: Record<Filter, string> = {
  all: "Tous",
  enabled: "Actifs",
  disabled: "Désactivés",
  updates: "Mise à jour disponible",
  problems: "Problèmes",
};

// Shown even when empty: the others only once something matches.
const ALWAYS_SHOWN: Filter[] = ["all", "enabled", "disabled"];

function matches(filter: Filter, plugin: PluginItem, updates: Map<string, PluginUpdate>, addon: Addon): boolean {
  switch (filter) {
    case "all":
      return true;
    case "enabled":
      return plugin.enabled;
    case "disabled":
      return !plugin.enabled;
    case "updates":
      return Boolean(updates.get(plugin.file_name)?.latest);
    case "problems":
      return pluginWarnings(plugin, addon).length > 0;
  }
}

/** Letters and digits only, case ignored: "simple voice" finds "SimpleVoiceChat.jar". */
function simplify(text: string): string {
  return text.toLocaleLowerCase("fr").replace(/[^\p{L}\p{N}]+/gu, "");
}

function DeletePanel({
  addon,
  plugin,
  pending,
  failure,
  onDelete,
  onCancel,
}: {
  addon: Addon;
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
        Supprimer « {plugin.file_name} » ? {addon.settingsKept} Le fichier ne pourra pas être récupéré, sauf depuis
        une sauvegarde.
      </p>
    </ConfirmDialog>
  );
}

export function UpdateLine({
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
  addon: Addon;
  plugins: PluginItem[];
  updates: Map<string, PluginUpdate>;
  /** Mods: what players need of each, by file name, when known. */
  players?: Partial<Record<string, PlayersSide>> | undefined;
  action: PluginAction;
  pending: boolean;
  /** Why the last action failed: shown in its confirmation. */
  failure: unknown;
  onAction: (action: PluginAction) => void;
  onToggle: (plugin: PluginItem) => void;
  onDelete: (plugin: PluginItem) => void;
  onUpdate: (plugin: PluginItem, versionId: string) => void;
}

/** The jars in plugins/ or mods/: what they are, where they come from, and what is wrong with them. */
export function InstalledPlugins({
  addon,
  plugins,
  updates,
  players = {},
  action,
  pending,
  failure,
  onAction,
  onToggle,
  onDelete,
  onUpdate,
}: InstalledPluginsProps) {
  const searchId = useId();
  const [text, setText] = useState("");
  const [chosen, setChosen] = useState<Filter>("all");
  if (plugins.length === 0) {
    return (
      <EmptyState icon={Puzzle} title={`Aucun ${addon.noun}`}>
        Cherchez-en un dans le catalogue, ou envoyez un .jar dans le dossier {addon.folder} depuis la section Fichiers.
      </EmptyState>
    );
  }
  const counts = Object.fromEntries(
    (Object.keys(FILTER_LABELS) as Filter[]).map((name) => [
      name,
      plugins.filter((plugin) => matches(name, plugin, updates, addon)).length,
    ]),
  ) as Record<Filter, number>;
  const shown = (Object.keys(FILTER_LABELS) as Filter[]).filter(
    (name) => ALWAYS_SHOWN.includes(name) || counts[name] > 0,
  );
  // A filter whose last plugin was fixed or updated disappears: back to all.
  const filter = shown.includes(chosen) ? chosen : "all";
  const wanted = simplify(text);
  const visible = plugins.filter(
    (plugin) =>
      matches(filter, plugin, updates, addon) &&
      (wanted === "" || simplify(`${plugin.name ?? ""} ${plugin.file_name}`).includes(wanted)),
  );
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-48 flex-1 sm:max-w-xs">
          <Label htmlFor={searchId} className="sr-only">
            Filtrer les {addon.plural} installés
          </Label>
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
          <Input
            id={searchId}
            type="search"
            className="pl-9"
            value={text}
            maxLength={100}
            placeholder="Filtrer par nom…"
            onChange={(event) => {
              setText(event.target.value);
            }}
          />
        </div>
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="État">
          {shown.map((name) => (
            <FilterChip
              key={name}
              active={filter === name}
              onClick={() => {
                setChosen(name);
              }}
            >
              {FILTER_LABELS[name]} ({String(counts[name])})
            </FilterChip>
          ))}
        </div>
      </div>
      {visible.length === 0 ? (
        <EmptyState icon={Search} title={`Aucun ${addon.noun} ne correspond`}>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              setText("");
              setChosen("all");
            }}
          >
            Effacer les filtres
          </Button>
        </EmptyState>
      ) : (
        <ul className="divide-y rounded-md border" aria-label={`${addon.title} installés`}>
          {visible.map((plugin) => {
            const title = plugin.name ?? plugin.file_name;
            const warnings = pluginWarnings(plugin, addon);
            const update = updates.get(plugin.file_name);
            const deleting = action?.kind === "delete" && action.fileName === plugin.file_name;
            return (
              <li key={plugin.file_name} className="space-y-2 p-3" aria-label={title}>
                <div className="flex flex-wrap items-start gap-3">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={plugin.enabled ? "font-medium" : "font-medium text-muted-foreground"}>{title}</span>
                      {plugin.version && <span className="text-sm text-muted-foreground">{plugin.version}</span>}
                      {plugin.from_modpack ? (
                        <Badge variant="outline" className="border-primary/40 text-primary">
                          Du modpack
                        </Badge>
                      ) : plugin.origin ? (
                        <Badge variant="outline">{SOURCE_LABELS[plugin.origin.source]}</Badge>
                      ) : (
                        <Badge variant="outline" className="text-muted-foreground">
                          Ajouté à la main
                        </Badge>
                      )}
                      {!plugin.enabled && <Badge variant="secondary">Désactivé</Badge>}
                      <PlayersBadge side={players[plugin.file_name]} />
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
                    addon={addon}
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
      )}
    </div>
  );
}
