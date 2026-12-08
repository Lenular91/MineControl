import { CheckCircle2 } from "lucide-react";
import { useState, type ReactNode } from "react";

import { errorMessage } from "@/api/client";
import {
  useApplyDatapacks,
  useDeleteDatapack,
  useInstallDatapack,
  usePluginUpdates,
  useServerAction,
  useServerDatapacks,
  useSetDatapackEnabled,
  useUpdateDatapack,
  type DatapackInstalled,
  type PluginUpdate,
  type ServerItem,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Notice } from "@/components/states/Notice";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ApplyBanner } from "@/features/servers/datapacks/ApplyBanner";
import { InstalledDatapacks } from "@/features/servers/datapacks/InstalledDatapacks";
import { DATAPACKS } from "@/features/servers/plugins/addons";
import { PluginCatalog } from "@/features/servers/plugins/PluginCatalog";
import { projectKey } from "@/features/servers/plugins/pluginLabels";
import { Section, UpdatesBar } from "@/features/servers/plugins/ServerPlugins";

type Tab = "installed" | "catalog";

const TAB_LABELS: Record<Tab, string> = { installed: "Installés", catalog: "Catalogue" };

function Done({ result, verb }: { result: DatapackInstalled; verb: string }) {
  const missing = result.missing_dependencies;
  let next = ".";
  if (!result.world_exists) next = " : il s'appliquera dès la création du monde.";
  else if (result.status === "stopped") next = " : il sera chargé au prochain démarrage.";
  return (
    <div className="space-y-1 text-sm" role="status">
      <p className="flex items-center gap-2">
        <CheckCircle2 className="size-4 text-primary" aria-hidden />
        {result.installed} {verb}
        {next}
      </p>
      {missing.length > 0 && (
        <p className="text-warning">
          Il demande aussi {missing.map((item) => item.name).join(", ")} : cherchez-le dans le catalogue et installez-le.
        </p>
      )}
    </div>
  );
}

/** The "Datapacks" tab: any server from Minecraft 1.13 (ADR 0034). */
export function ServerDatapacks({ server }: { server: ServerItem }) {
  const [tab, setTab] = useState<Tab>("installed");
  const [deleting, setDeleting] = useState<string | null>(null);
  const [checkRequested, setCheckRequested] = useState(false);
  const [done, setDone] = useState<{ result: DatapackInstalled; verb: string } | null>(null);
  const datapacks = useServerDatapacks(server.id);
  const updates = usePluginUpdates(server.id, checkRequested, "datapacks");
  const toggle = useSetDatapackEnabled(server.id);
  const remove = useDeleteDatapack(server.id);
  const install = useInstallDatapack(server.id);
  const update = useUpdateDatapack(server.id);
  const apply = useApplyDatapacks(server.id);
  const restart = useServerAction();
  const mutations = [toggle, remove, install, update];
  const busy = mutations.some((mutation) => mutation.isPending);
  const failure = mutations.find((mutation) => mutation.error)?.error;

  const start = () => {
    for (const mutation of [...mutations, apply]) mutation.reset();
    setDone(null);
  };

  if (datapacks.isPending) {
    return (
      <Section addon={DATAPACKS}>
        <div className="space-y-3" aria-busy="true" aria-label="Chargement">
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-24 w-full" />
        </div>
      </Section>
    );
  }
  if (!datapacks.data) {
    return (
      <Section addon={DATAPACKS}>
        <ErrorState
          title="Impossible de charger les datapacks"
          error={datapacks.error}
          onRetry={() => void datapacks.refetch()}
        />
      </Section>
    );
  }
  const data = datapacks.data;
  if (!data.supported) {
    return (
      <Section addon={DATAPACKS}>
        <Notice>Les datapacks existent à partir de Minecraft 1.13.</Notice>
      </Section>
    );
  }

  const byFile = new Map<string, PluginUpdate>((updates.data?.items ?? []).map((item) => [item.file_name, item]));
  const installed = new Set(
    data.items.flatMap((item) => (item.origin ? [projectKey("modrinth", item.origin.project_id)] : [])),
  );
  let content: ReactNode;
  if (tab === "installed") {
    content = (
      <div className="space-y-3">
        <UpdatesBar
          addon={DATAPACKS}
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
        <InstalledDatapacks
          datapacks={data.items}
          worldExists={data.world_exists}
          updates={byFile}
          deleting={deleting}
          pending={busy}
          failure={failure}
          onAskDelete={(fileName) => {
            start();
            setDeleting(fileName);
          }}
          onToggle={(pack) => {
            start();
            setDeleting(null);
            toggle.mutate({ file_name: pack.file_name, enabled: !pack.enabled });
          }}
          onDelete={(pack) => {
            remove.mutate(pack.file_name, {
              onSuccess: () => {
                setDeleting(null);
              },
            });
          }}
          onUpdate={(pack, versionId) => {
            start();
            setDeleting(null);
            update.mutate(
              { file_name: pack.file_name, version_id: versionId },
              {
                onSuccess: (result) => {
                  setDone({ result, verb: "mis à jour" });
                },
              },
            );
          }}
        />
      </div>
    );
  } else {
    content = (
      <PluginCatalog
        addon={DATAPACKS}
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
    <Section addon={DATAPACKS}>
      <div className="space-y-4">
        {!data.world_exists && (
          <Notice>
            Le monde n'existe pas encore : les datapacks s'appliqueront dès sa création, génération du terrain comprise.
          </Notice>
        )}
        {data.pending && (
          <ApplyBanner
            pending={data.pending}
            busy={apply.isPending || restart.isPending}
            failure={apply.error ?? restart.error}
            onApply={() => {
              start();
              apply.mutate();
            }}
            onRestart={() => {
              start();
              restart.mutate(
                { serverId: server.id, action: "restart" },
                { onSuccess: () => void datapacks.refetch() },
              );
            }}
          />
        )}
        <div className="flex flex-wrap gap-1" role="group" aria-label="Vue des datapacks">
          {(Object.keys(TAB_LABELS) as Tab[]).map((name) => (
            <Button
              key={name}
              type="button"
              size="sm"
              variant={name === tab ? "secondary" : "ghost"}
              aria-pressed={name === tab}
              onClick={() => {
                setTab(name);
                setDeleting(null);
              }}
            >
              {TAB_LABELS[name]}
              {name === "installed" && ` (${String(data.items.length)})`}
            </Button>
          ))}
        </div>
        {busy && (
          <p className="text-sm text-muted-foreground" role="status">
            {install.isPending || update.isPending ? "Téléchargement et vérification…" : "Enregistrement…"}
          </p>
        )}
        {failure && !deleting && (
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
