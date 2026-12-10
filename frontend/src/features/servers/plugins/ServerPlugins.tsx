import { Blocks, CheckCircle2, Package, Puzzle, RefreshCw, Share2 } from "lucide-react";
import { useState, type ReactNode } from "react";

import { errorMessage } from "@/api/client";
import {
  useDeletePlugin,
  useInstallPlugin,
  useModPlayers,
  usePluginUpdates,
  useServerPlugins,
  useSetPluginEnabled,
  useUpdatePlugin,
  type PluginInstalled,
  type PluginUpdate,
  type ServerItem,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Notice } from "@/components/states/Notice";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { addonFor, type Addon } from "@/features/servers/plugins/addons";
import { InstalledPlugins, type PluginAction } from "@/features/servers/plugins/InstalledPlugins";
import { ModpackCard } from "@/features/servers/plugins/ModpackCard";
import { PluginCatalog } from "@/features/servers/plugins/PluginCatalog";
import { projectKey } from "@/features/servers/plugins/pluginLabels";
import { ShareModsDialog } from "@/features/servers/plugins/ShareModsDialog";
import { SOFTWARE_LABELS } from "@/lib/labels";

type Tab = "installed" | "catalog";

const TAB_LABELS: Record<Tab, string> = { installed: "Installés", catalog: "Catalogue" };

export function Section({ addon, children }: { addon: Addon; children: ReactNode }) {
  const Icon = addon.kind === "mods" ? Blocks : addon.kind === "datapacks" ? Package : Puzzle;
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Icon className="size-4 text-primary" aria-hidden />
          {addon.title}
        </CardTitle>
        <CardDescription>{addon.description}</CardDescription>
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  );
}

function Done({ result, verb }: { result: PluginInstalled; verb: string }) {
  const missing = result.missing_dependencies;
  return (
    <div className="space-y-1 text-sm" role="status">
      <p className="flex items-center gap-2">
        <CheckCircle2 className="size-4 text-primary" aria-hidden />
        {result.installed} {verb}
        {result.status === "stopped" ? "." : " : redémarrez le serveur pour le charger."}
      </p>
      {missing.length > 0 && (
        <p className="text-warning">
          Il demande aussi {missing.map((item) => item.name).join(", ")} : cherchez-le dans le catalogue et installez-le.
        </p>
      )}
    </div>
  );
}

export function UpdatesBar({
  addon,
  checking,
  checked,
  available,
  tracked,
  failed,
  onCheck,
}: {
  addon: Addon;
  checking: boolean;
  checked: boolean;
  available: number;
  tracked: number;
  failed: boolean;
  onCheck: () => void;
}) {
  let summary = `Les mises à jour des ${addon.plural} installés depuis le catalogue sont vérifiées à la demande.`;
  if (checked && tracked === 0) summary = `Aucun ${addon.noun} installé depuis le catalogue : rien à vérifier.`;
  else if (checked && available > 0) {
    summary = `${String(available)} mise${available > 1 ? "s" : ""} à jour disponible${available > 1 ? "s" : ""}.`;
  } else if (checked && !failed) summary = "Tout est à jour.";
  return (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <p className="text-sm text-muted-foreground" role="status">
        {summary}
      </p>
      <Button type="button" variant="outline" size="sm" disabled={checking} onClick={onCheck}>
        <RefreshCw className={checking ? "animate-spin" : undefined} />
        Vérifier les mises à jour
      </Button>
    </div>
  );
}

/** A Paper server's plugins, or a mod loader's mods (and the modpack it was made from): installed ones, updates, the catalogue. */
export function ServerPlugins({ server }: { server: ServerItem }) {
  const addon = addonFor(server);
  if (server.software !== addon.software) {
    return (
      <Section addon={addon}>
        <Notice>
          Les {addon.plural} demandent un serveur {addon.softwareLabel}. Ce serveur {SOFTWARE_LABELS[server.software]}{" "}
          n'en charge pas : créez un serveur {addon.softwareLabel} pour en ajouter.
        </Notice>
      </Section>
    );
  }
  if (server.software === "paper") return <Addons server={server} addon={addon} />; // modpacks: mod loaders only
  return <ModdedServer server={server} addon={addon} />;
}

/** A mod loader's server: its modpack, the players' share, its mods. */
function ModdedServer({ server, addon }: { server: ServerItem; addon: Addon }) {
  const [sharing, setSharing] = useState(false);
  const installed = server.install_state === "installed";
  const share = () => {
    setSharing(true);
  };
  return (
    <div className="space-y-4">
      <ModpackCard server={server} onShare={installed ? share : undefined} />
      {installed &&
        (sharing ? (
          <ShareModsDialog
            server={server}
            onClose={() => {
              setSharing(false);
            }}
          />
        ) : (
          <div className="flex justify-end">
            <Button type="button" variant="outline" size="sm" onClick={share}>
              <Share2 />
              Partager avec les joueurs
            </Button>
          </div>
        ))}
      <Addons server={server} addon={addon} />
    </div>
  );
}

function Addons({ server, addon }: { server: ServerItem; addon: Addon }) {
  const [tab, setTab] = useState<Tab>("installed");
  const [action, setAction] = useState<PluginAction>(null);
  const [checkRequested, setCheckRequested] = useState(false);
  const [done, setDone] = useState<{ result: PluginInstalled; verb: string } | null>(null);
  const kind = addon.kind;
  const plugins = useServerPlugins(server.id, kind);
  const updates = usePluginUpdates(server.id, checkRequested, kind);
  const toggle = useSetPluginEnabled(server.id, kind);
  const remove = useDeletePlugin(server.id, kind);
  const install = useInstallPlugin(server.id, kind);
  const update = useUpdatePlugin(server.id, kind);
  const players = useModPlayers(server.id, kind === "mods");
  const mutations = [toggle, remove, install, update];
  const busy = mutations.some((mutation) => mutation.isPending);
  const failure = mutations.find((mutation) => mutation.error)?.error;

  const start = () => {
    for (const mutation of mutations) mutation.reset();
    setDone(null);
  };

  let content: ReactNode;
  if (plugins.isPending) {
    content = (
      <div className="space-y-3" aria-busy="true" aria-label="Chargement">
        <Skeleton className="h-10 w-full" />
        <Skeleton className="h-24 w-full" />
      </div>
    );
  } else if (!plugins.data) {
    content = (
      <ErrorState
        title={`Impossible de charger les ${addon.plural}`}
        error={plugins.error}
        onRetry={() => void plugins.refetch()}
      />
    );
  } else {
    const items = plugins.data.items;
    const byFile = new Map<string, PluginUpdate>(
      (updates.data?.items ?? []).map((item) => [item.file_name, item]),
    );
    const installed = new Set(
      items.flatMap((item) => (item.origin ? [projectKey(item.origin.source, item.origin.project_id)] : [])),
    );
    content =
      tab === "installed" ? (
        <div className="space-y-3">
          <UpdatesBar
            addon={addon}
            checking={updates.isFetching}
            checked={updates.data !== undefined}
            available={(updates.data?.items ?? []).filter((item) => item.latest).length}
            tracked={updates.data?.items.length ?? 0}
            failed={(updates.data?.items ?? []).some((item) => item.error_code)}
            onCheck={() => {
              if (checkRequested) void updates.refetch();
              else setCheckRequested(true);
            }}
          />
          {updates.error && (
            <p className="text-sm text-destructive" role="alert">
              {errorMessage(updates.error)}
            </p>
          )}
          <InstalledPlugins
            addon={addon}
            plugins={items}
            players={players.data?.items}
            updates={byFile}
            action={action}
            pending={busy}
            failure={failure}
            onAction={(next) => {
              start();
              setAction(next);
            }}
            onToggle={(plugin) => {
              start();
              setAction(null);
              toggle.mutate({ file_name: plugin.file_name, enabled: !plugin.enabled });
            }}
            onDelete={(plugin) => {
              remove.mutate(plugin.file_name, {
                onSuccess: () => {
                  setAction(null);
                },
              });
            }}
            onUpdate={(plugin, versionId) => {
              start();
              setAction(null);
              update.mutate(
                { file_name: plugin.file_name, version_id: versionId },
                {
                  onSuccess: (result) => {
                    setDone({ result, verb: "mis à jour" });
                  },
                },
              );
            }}
          />
        </div>
      ) : (
        <PluginCatalog
          addon={addon}
          serverId={server.id}
          installed={installed}
          pending={busy}
          onInstall={(project, version) => {
            start();
            install.mutate(
              { source: project.source, project_id: project.project_id, version_id: version.version_id },
              {
                onSuccess: (result) => {
                  setDone({ result, verb: "installé" });
                },
              },
            );
          }}
        />
      );
  }

  return (
    <Section addon={addon}>
      <div className="space-y-4">
        {server.status !== "stopped" && (
          <Notice tone="warning">
            Le serveur est en marche : les changements seront pris en compte à son prochain démarrage. Un {addon.noun}{" "}
            chargé ne peut pas être remplacé ni supprimé avant l'arrêt.
          </Notice>
        )}
        <div className="flex flex-wrap gap-1" role="group" aria-label={`Vue des ${addon.plural}`}>
          {(Object.keys(TAB_LABELS) as Tab[]).map((name) => (
            <Button
              key={name}
              type="button"
              size="sm"
              variant={name === tab ? "secondary" : "ghost"}
              aria-pressed={name === tab}
              onClick={() => {
                setTab(name);
                setAction(null);
              }}
            >
              {TAB_LABELS[name]}
              {name === "installed" && plugins.data && ` (${String(plugins.data.items.length)})`}
            </Button>
          ))}
        </div>
        {busy && (
          <p className="text-sm text-muted-foreground" role="status">
            {install.isPending || update.isPending ? "Téléchargement et vérification…" : "Enregistrement…"}
          </p>
        )}
        {failure && (
          <p className="text-sm text-destructive" role="alert">
            {errorMessage(failure)}
          </p>
        )}
        {done && <Done result={done.result} verb={done.verb} />}
        {content}
      </div>
    </Section>
  );
}
