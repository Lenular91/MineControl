import { Trash2 } from "lucide-react";
import { useState } from "react";

import { useRemoveJavaRuntime, type ManagedRuntime } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { formatDateTime } from "@/lib/format";

function RuntimeRow({ runtime }: { runtime: ManagedRuntime }) {
  const remove = useRemoveJavaRuntime();
  const [confirming, setConfirming] = useState(false);

  return (
    <li className="space-y-3 rounded-lg border p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <p className="font-medium">
            Java {runtime.major} <span className="text-muted-foreground">· {runtime.version}</span>
          </p>
          <p className="truncate font-mono text-xs text-muted-foreground" title={runtime.path}>
            {runtime.path}
          </p>
          <p className="text-xs text-muted-foreground">
            Installé le {formatDateTime(new Date(runtime.installed_at))} · {runtime.architecture}
          </p>
        </div>
        {!confirming && (
          <Button variant="outline" size="sm" onClick={() => { setConfirming(true); }}>
            <Trash2 />
            Supprimer
          </Button>
        )}
      </div>
      {confirming && (
        <div
          role="group"
          aria-label="Confirmer la suppression"
          className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-destructive/40 bg-destructive/10 p-3"
        >
          <p className="text-sm">
            Supprimer définitivement Java {runtime.major} ({runtime.version}) ?
          </p>
          <div className="flex gap-2">
            <Button
              variant="ghost"
              size="sm"
              disabled={remove.isPending}
              onClick={() => { setConfirming(false); remove.reset(); }}
            >
              Annuler
            </Button>
            <Button
              variant="destructive"
              size="sm"
              disabled={remove.isPending}
              onClick={() => { remove.mutate(runtime.id); }}
            >
              Confirmer la suppression
            </Button>
          </div>
        </div>
      )}
      {remove.isError && <ErrorState title="Suppression impossible" error={remove.error} />}
    </li>
  );
}

/** Java runtimes installed by MineControl: the only ones servers use. */
export function RuntimeList({ runtimes }: { runtimes: readonly ManagedRuntime[] }) {
  return (
    <ul className="space-y-3" aria-label="Java installés par MineControl">
      {runtimes.map((runtime) => (
        <RuntimeRow key={runtime.id} runtime={runtime} />
      ))}
    </ul>
  );
}
