import { Trash2 } from "lucide-react";
import { useState } from "react";

import { useRemoveJavaRuntime, type ManagedRuntime } from "@/api/queries";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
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
        <ConfirmDialog
          title="Confirmer la suppression"
          confirmLabel="Confirmer la suppression"
          pending={remove.isPending}
          failure={remove.isError ? { title: "Suppression impossible", error: remove.error } : null}
          onConfirm={() => { remove.mutate(runtime.id); }}
          onCancel={() => { setConfirming(false); remove.reset(); }}
        >
          <p>Supprimer définitivement Java {runtime.major} ({runtime.version}) ?</p>
        </ConfirmDialog>
      )}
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
