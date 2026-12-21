import { CheckCircle2, Wrench } from "lucide-react";
import { useState, type ReactNode } from "react";

import { errorMessage } from "@/api/client";
import {
  serverIconUrl, useServers, useSetDifficulty, useSystem, useUpdateServer, type ServerItem,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Notice } from "@/components/states/Notice";
import { Button } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/input";
import { DIFFICULTY_LABELS } from "@/lib/labels";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  formFromServer,
  toUpdate,
  validateSettings,
  type ServerForm,
  type SettingsField,
} from "@/features/servers/create/form";
import { SettingsStep } from "@/features/servers/create/SettingsStep";

const ALL_FIELDS: ReadonlySet<SettingsField> = new Set([
  "name",
  "memoryMinMb",
  "memoryMaxMb",
  "port",
  "maxPlayers",
  "motd",
]);

/** The only setting Minecraft applies while running: sent in game, kept for the next start. */
function LiveDifficulty({ server }: { server: ServerItem }) {
  const set = useSetDifficulty(server.id);
  const running = server.status === "running";
  return (
    <div className="space-y-1.5 rounded-lg border bg-background/40 p-3">
      <label className="flex flex-wrap items-center gap-3 text-sm font-medium">
        Difficulté en jeu
        <NativeSelect className="w-auto" value={server.difficulty} disabled={!running || set.isPending}
          onChange={(event) => { set.mutate(event.target.value as ServerItem["difficulty"]); }}>
          {Object.entries(DIFFICULTY_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </NativeSelect>
      </label>
      {set.error ? <p className="text-sm text-destructive" role="alert">{errorMessage(set.error)}</p>
        : set.isSuccess ? <p className="text-sm text-muted-foreground" role="status">Difficulté changée en jeu et gardée pour le prochain démarrage.</p>
        : <p className="text-xs text-muted-foreground">Appliquée tout de suite, sans redémarrer.</p>}
    </div>
  );
}

interface ConfigurationFormProps {
  server: ServerItem;
  others: readonly ServerItem[];
  systemMemoryMb: number;
}

function ConfigurationForm({ server, others, systemMemoryMb }: ConfigurationFormProps) {
  const update = useUpdateServer(server.id);
  const [draft, setDraft] = useState<Partial<ServerForm>>({});
  const [saved, setSaved] = useState(false);
  const form: ServerForm = { ...formFromServer(server), ...draft };
  const errors = validateSettings(form, { systemMemoryMb, servers: others });
  const invalid = Object.keys(errors).length > 0;
  const request = toUpdate(form, server);
  const count = Object.keys(request).length;
  const stopped = server.status === "stopped";
  const busy = update.isPending;

  return (
    <form
      className="space-y-4"
      aria-label="Configuration du serveur"
      onSubmit={(event) => {
        event.preventDefault();
        if (count === 0 || invalid || !stopped) return;
        update.mutate(request, {
          onSuccess: () => {
            setDraft({});
            setSaved(true);
          },
        });
      }}
    >
      {!stopped && <>
        <Notice tone="warning">Arrêtez le serveur pour modifier le reste de sa configuration : elle est lue au démarrage.</Notice>
        <LiveDifficulty server={server} />
      </>}
      <fieldset disabled={!stopped || busy} className="min-w-0 disabled:opacity-70">
        <SettingsStep
          form={form}
          errors={errors}
          shown={ALL_FIELDS}
          systemMemoryMb={systemMemoryMb}
          iconUrl={serverIconUrl(server)}
          onChange={(changes) => {
            setSaved(false);
            update.reset();
            setDraft((current) => ({ ...current, ...changes }));
          }}
          onBlur={() => undefined}
        />
      </fieldset>
      <div className="flex flex-wrap items-center justify-end gap-3 border-t pt-4">
        {update.error ? (
          <p className="mr-auto text-sm text-destructive" role="alert">
            {errorMessage(update.error)}
          </p>
        ) : saved ? (
          <p className="mr-auto flex items-center gap-2 text-sm text-muted-foreground" role="status">
            <CheckCircle2 className="size-4 text-primary" aria-hidden />
            Configuration enregistrée : elle s'applique au prochain démarrage.
          </p>
        ) : (
          <p className="mr-auto text-sm text-muted-foreground tabular-nums">
            {count === 0 ? "Aucun changement." : `${String(count)} changement${count > 1 ? "s" : ""} à enregistrer.`}
          </p>
        )}
        <Button
          type="button"
          variant="ghost"
          disabled={count === 0 || busy}
          onClick={() => {
            update.reset();
            setDraft({});
          }}
        >
          Annuler les changements
        </Button>
        <Button type="submit" disabled={count === 0 || invalid || !stopped || busy}>
          Enregistrer
        </Button>
      </div>
    </form>
  );
}

/** Memory, port, players, game mode and message: what MineControl starts the server with. */
export function ServerConfiguration({ server }: { server: ServerItem }) {
  const system = useSystem();
  const servers = useServers();
  let content: ReactNode;
  if (system.isPending || servers.isPending) {
    content = <Skeleton className="h-64 w-full" aria-label="Chargement" />;
  } else if (!system.data || !servers.data) {
    content = (
      <ErrorState
        title="Impossible de préparer la configuration"
        error={system.error ?? servers.error}
        onRetry={() => {
          void system.refetch();
          void servers.refetch();
        }}
      />
    );
  } else {
    content = (
      <ConfigurationForm
        server={server}
        others={servers.data.items.filter((item) => item.id !== server.id)}
        systemMemoryMb={Math.floor(system.data.memory.total_bytes / 2 ** 20)}
      />
    );
  }
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Wrench className="size-4 text-primary" aria-hidden />
          Configuration
        </CardTitle>
        <CardDescription>Nom, mémoire, port, joueurs, mode de jeu, options Java et message d'accueil du serveur.</CardDescription>
      </CardHeader>
      <CardContent>{content}</CardContent>
    </Card>
  );
}
