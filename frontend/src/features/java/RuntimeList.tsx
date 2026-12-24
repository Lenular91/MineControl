import { Trash2, X } from "lucide-react";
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
            {runtime.system ? "Paquets Linux, mis à jour par le système · choisi" : "Installé"} le{" "}
            {formatDateTime(new Date(runtime.installed_at))} · {runtime.architecture}
          </p>
        </div>
        {!confirming && (
          <Button variant="outline" size="sm" onClick={() => { setConfirming(true); }}>
            {runtime.system ? <X /> : <Trash2 />}
            {runtime.system ? "Ne plus utiliser" : "Supprimer"}
          </Button>
        )}
      </div>
      {confirming && (
        <ConfirmDialog
          title={runtime.system ? "Ne plus utiliser ce Java ?" : "Confirmer la suppression"}
          confirmLabel={runtime.system ? "Ne plus l'utiliser" : "Confirmer la suppression"}
          pending={remove.isPending}
          failure={remove.isError ? { title: "Suppression impossible", error: remove.error } : null}
          onConfirm={() => { remove.mutate(runtime.id); }}
          onCancel={() => { setConfirming(false); remove.reset(); }}
        >
          <p>
            {runtime.system
              ? `Java ${String(runtime.major)} reste installé sur Linux : seul MineControl arrête de s'en servir.`
              : `Supprimer définitivement Java ${String(runtime.major)} (${runtime.version}) ?`}
          </p>
        </ConfirmDialog>
      )}
    </li>
  );
}

/** The only Java servers use: installed by MineControl, or chosen from the Linux packages. */
export function RuntimeList({ runtimes }: { runtimes: readonly ManagedRuntime[] }) {
  return (
    <ul className="space-y-3" aria-label="Java des serveurs">
      {runtimes.map((runtime) => (
        <RuntimeRow key={runtime.id} runtime={runtime} />
      ))}
    </ul>
  );
}
