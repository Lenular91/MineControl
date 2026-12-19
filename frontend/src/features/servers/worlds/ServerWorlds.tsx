import { ArrowRight, CheckCircle2, Copy, Flame, Map, Orbit, RefreshCw, Trees, Upload } from "lucide-react";
import { useState } from "react";

import type { ServerItem } from "@/api/queries";
import { useWorlds, type World } from "@/api/queries/worlds";
import { ErrorState } from "@/components/states/ErrorState";
import { Notice } from "@/components/states/Notice";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDateTime } from "@/lib/format";

import { WorldDialog, type Operation } from "./WorldDialog";

function Dimensions({ world }: { world: World }) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
      <span className="inline-flex items-center gap-1"><Trees className="size-3.5" aria-hidden />Surface</span>
      {world.nether && <span className="inline-flex items-center gap-1"><Flame className="size-3.5" aria-hidden />Nether</span>}
      {world.end && <span className="inline-flex items-center gap-1"><Orbit className="size-3.5" aria-hidden />End</span>}
      <time dateTime={world.modified_at} title="Dernière modification de level.dat">
        Modifié le {formatDateTime(new Date(world.modified_at))}
      </time>
    </div>
  );
}

export function ServerWorlds({ server }: { server: ServerItem }) {
  const { data, isFetching, isError, error, refetch } = useWorlds(server.id, server.status);
  const [operation, setOperation] = useState<Operation | null>(null);
  const [success, setSuccess] = useState("");
  const running = server.status !== "stopped";
  const disabled = running || !data || data.busy || isError;
  const worlds = data?.worlds ?? [];
  const selected = worlds.find((w) => w.name.toLowerCase() === data?.current.toLowerCase());
  const others = worlds.filter((w) => w !== selected);

  function open(next: Operation) {
    setSuccess("");
    setOperation(next);
  }

  function duplicate(world: World) {
    return (
      <Button variant="outline" size="sm" disabled={disabled}
        onClick={() => { open({ kind: "duplicate", source: world.name }); }}>
        <Copy aria-hidden />Dupliquer
      </Button>
    );
  }

  return (
    <section aria-label="Mondes" className="@container/worlds space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="flex items-center gap-2 font-semibold">
          <Map className="size-5 text-primary" aria-hidden />Mondes
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" disabled={disabled} onClick={() => { open({ kind: "import" }); }}>
            <Upload aria-hidden />Importer une carte
          </Button>
          <Button size="icon-sm" variant="outline" aria-label="Actualiser les mondes" title="Actualiser les mondes"
            disabled={isFetching} onClick={() => { void refetch(); }}>
            <RefreshCw aria-hidden className={isFetching ? "animate-spin" : ""} />
          </Button>
        </div>
      </div>
      {isError && <ErrorState title="Impossible de lister les mondes" error={error} onRetry={() => { void refetch(); }} />}
      {!data && !isError && <Skeleton className="h-32 w-full" />}
      {data && (
        <>
          {running ? (
            <Notice>Arrêtez le serveur pour importer, dupliquer ou changer de monde.</Notice>
          ) : data.busy ? (
            <Notice>Une opération est en cours sur les mondes de ce serveur.</Notice>
          ) : data.pregen_pending && (
            <Notice tone="warning">Terminez la pré-génération avant de changer de monde. Si elle est en pause, reprenez-la sur le serveur démarré.</Notice>
          )}
          {success && <Notice tone="success" className="wrap-anywhere">{success}</Notice>}
          <article aria-label="Monde sélectionné"
            className="flex flex-col items-start gap-4 rounded-xl border border-primary/30 bg-linear-to-r from-primary/10 to-card p-4 @min-[26rem]/worlds:p-5 @min-[32rem]/worlds:flex-row @min-[32rem]/worlds:items-center @min-[32rem]/worlds:justify-between">
            <div className="min-w-0 space-y-2">
              <p className="flex items-center gap-1.5 text-xs font-medium text-primary">
                <CheckCircle2 className="size-4 shrink-0" aria-hidden />Au prochain démarrage
              </p>
              <h3 className="text-xl font-semibold tracking-tight wrap-anywhere">{data.current}</h3>
              {selected ? <Dimensions world={selected} /> : (
                <p className="text-sm text-muted-foreground">
                  Aucun fichier level.dat détecté. Le serveur pourra générer ce monde au démarrage.
                </p>
              )}
            </div>
            {selected && duplicate(selected)}
          </article>
          <h3 className="flex items-center gap-2 pt-1 text-sm font-medium">
            Autres mondes <span className="text-muted-foreground">({others.length})</span>
          </h3>
          {others.length === 0 ? (
            <p className="rounded-xl border border-dashed p-5 text-sm text-muted-foreground">
              Les cartes importées et les copies apparaîtront ici. Vous pourrez ensuite choisir celle à charger.
            </p>
          ) : (
            <ul className="divide-y rounded-xl border bg-card">
              {others.map((world) => (
                <li key={world.name} className="flex flex-col gap-3 p-4 @min-[26rem]/worlds:p-5 @min-[36rem]/worlds:flex-row @min-[36rem]/worlds:items-center @min-[36rem]/worlds:justify-between">
                  <div className="min-w-0 space-y-2">
                    <h4 className="font-medium wrap-anywhere">{world.name}</h4>
                    <Dimensions world={world} />
                  </div>
                  <div className="flex shrink-0 flex-wrap gap-2">
                    {duplicate(world)}
                    <Button size="sm" variant="secondary" disabled={disabled || data.pregen_pending}
                      onClick={() => { open({ kind: "select", target: world.name, current: data.current }); }}>
                      Utiliser<ArrowRight aria-hidden />
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          )}
          {operation && (
            <WorldDialog
              serverId={server.id}
              operation={operation}
              names={[data.current, ...worlds.map((w) => w.name)]}
              disabled={disabled || (operation.kind === "select" && data.pregen_pending)}
              onClose={() => { setOperation(null); }}
              onDone={(message) => { setSuccess(message); setOperation(null); }}
            />
          )}
        </>
      )}
    </section>
  );
}
