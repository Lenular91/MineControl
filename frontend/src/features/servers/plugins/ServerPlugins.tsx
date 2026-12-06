import { CheckCircle2, Puzzle, RefreshCw } from "lucide-react";
import { useState, type ReactNode } from "react";

import { errorMessage } from "@/api/client";
import {
  useDeletePlugin,
  useInstallPlugin,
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
import { InstalledPlugins, type PluginAction } from "@/features/servers/plugins/InstalledPlugins";
import { PluginCatalog } from "@/features/servers/plugins/PluginCatalog";
import { projectKey } from "@/features/servers/plugins/pluginLabels";

type Tab = "installed" | "catalog";

const TAB_LABELS: Record<Tab, string> = { installed: "Installés", catalog: "Catalogue" };

function Section({ children }: { children: ReactNode }) {
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Puzzle className="size-4 text-primary" aria-hidden />
          Plugins
        </CardTitle>
        <CardDescription>Plugins Paper, depuis Modrinth et Hangar : vérifiés avant d'être installés.</CardDescription>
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

function UpdatesBar({
  checking,
  checked,
  available,
  tracked,
  failed,
  onCheck,
}: {
  checking: boolean;
  checked: boolean;
  available: number;
  tracked: number;
  failed: boolean;
  onCheck: () => void;
}) {
  let summary = "Les mises à jour des plugins installés depuis le catalogue sont vérifiées à la demande.";
  if (checked && tracked === 0) summary = "Aucun plugin installé depuis le catalogue : rien à vérifier.";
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

/** A Paper server's plugins: installed ones, updates, and the catalogue. */
export function ServerPlugins({ server }: { server: ServerItem }) {
  if (server.software !== "paper") {
    return (
      <Section>
        <Notice>
          Les plugins demandent un serveur Paper. Ce serveur Vanilla n'en charge pas : créez un serveur Paper pour en
          ajouter.
        </Notice>
      </Section>
    );
  }
  return <PaperPlugins server={server} />;
}

function PaperPlugins({ server }: { server: ServerItem }) {
  const [tab, setTab] = useState<Tab>("installed");
  const [action, setAction] = useState<PluginAction>(null);
  const [checkRequested, setCheckRequested] = useState(false);
  const [done, setDone] = useState<{ result: PluginInstalled; verb: string } | null>(null);
  const plugins = useServerPlugins(server.id);
  const updates = usePluginUpdates(server.id, checkRequested);
  const toggle = useSetPluginEnabled(server.id);
  const remove = useDeletePlugin(server.id);
  const install = useInstallPlugin(server.id);
  const update = useUpdatePlugin(server.id);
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
        title="Impossible de charger les plugins"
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
            plugins={items}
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
    <Section>
      <div className="space-y-4">
        {server.status !== "stopped" && (
          <Notice tone="warning">
            Le serveur est en marche : les changements seront pris en compte à son prochain démarrage. Un plugin chargé
            ne peut pas être remplacé ni supprimé avant l'arrêt.
          </Notice>
        )}
        <div className="flex flex-wrap gap-1" role="group" aria-label="Vue des plugins">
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
