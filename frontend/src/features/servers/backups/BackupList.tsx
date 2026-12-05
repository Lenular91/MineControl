import { Download, RotateCcw, Trash2 } from "lucide-react";

import { backupDownloadUrl, type BackupItem, type ServerItem } from "@/api/queries";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { KIND_LABELS } from "@/features/servers/backups/backupLabels";
import { ConfirmByName } from "@/features/servers/ConfirmByName";
import { formatBytes, formatDateTime } from "@/lib/format";

export type Pending = { action: "restore" | "delete"; backup: BackupItem } | null;

function DeletePanel({
  backup,
  pending,
  onConfirm,
  onCancel,
}: {
  backup: BackupItem;
  pending: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <div
      role="group"
      aria-label="Confirmer la suppression de la sauvegarde"
      className="space-y-3 rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm"
    >
      <p>
        Supprimer la sauvegarde du {formatDateTime(new Date(backup.created_at))} ({formatBytes(backup.size_bytes)}) ?
        Elle ne pourra plus être restaurée.
      </p>
      <div className="flex flex-wrap justify-end gap-2">
        <Button variant="ghost" size="sm" disabled={pending} onClick={onCancel}>
          Annuler
        </Button>
        <Button variant="destructive" size="sm" disabled={pending} onClick={onConfirm}>
          Supprimer
        </Button>
      </div>
    </div>
  );
}

interface BackupListProps {
  server: ServerItem;
  backups: BackupItem[];
  restoreBlocked: string | null;
  locked: boolean;
  pending: Pending;
  busy: boolean;
  onAsk: (pending: Pending) => void;
  onRestore: (backup: BackupItem, confirm: string) => void;
  onDelete: (backup: BackupItem) => void;
}

/** The finished backups, newest first, each with what can be done with it. */
export function BackupList({
  server,
  backups,
  restoreBlocked,
  locked,
  pending,
  busy,
  onAsk,
  onRestore,
  onDelete,
}: BackupListProps) {
  if (backups.length === 0) {
    return <p className="text-sm text-muted-foreground">Aucune sauvegarde pour l'instant.</p>;
  }
  return (
    <ul className="divide-y" aria-label="Sauvegardes">
      {backups.map((backup) => {
        const when = formatDateTime(new Date(backup.created_at));
        const asked = pending?.backup.id === backup.id ? pending.action : null;
        return (
          <li key={backup.id} className="space-y-3 py-3 first:pt-0 last:pb-0">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="min-w-0 space-y-1">
                <p className="flex flex-wrap items-center gap-2 text-sm font-medium">
                  {when}
                  <Badge variant={backup.kind === "manual" ? "secondary" : "outline"}>{KIND_LABELS[backup.kind]}</Badge>
                </p>
                {backup.label && (
                  <p className="truncate text-sm" title={backup.label}>
                    {backup.label}
                  </p>
                )}
                <p className="text-xs text-muted-foreground tabular-nums">
                  {formatBytes(backup.size_bytes)} · {String(backup.file_count)} fichiers · Minecraft{" "}
                  {backup.minecraft_version}
                  {backup.running && " · serveur en marche"}
                </p>
              </div>
              <div className="flex flex-wrap gap-1">
                <Button asChild variant="ghost" size="sm">
                  <a href={backupDownloadUrl(server.id, backup.id)} download aria-label={`Télécharger la sauvegarde du ${when}`}>
                    <Download />
                    Télécharger
                  </a>
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  disabled={locked || restoreBlocked !== null}
                  title={restoreBlocked ?? undefined}
                  aria-label={`Restaurer la sauvegarde du ${when}`}
                  onClick={() => {
                    onAsk({ action: "restore", backup });
                  }}
                >
                  <RotateCcw />
                  Restaurer
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  disabled={locked}
                  aria-label={`Supprimer la sauvegarde du ${when}`}
                  onClick={() => {
                    onAsk({ action: "delete", backup });
                  }}
                >
                  <Trash2 />
                  Supprimer
                </Button>
              </div>
            </div>
            {asked === "restore" && (
              <ConfirmByName
                title="Confirmer la restauration"
                name={server.name}
                confirmLabel="Restaurer"
                pending={busy}
                onConfirm={(typed) => {
                  onRestore(backup, typed);
                }}
                onCancel={() => {
                  onAsk(null);
                }}
              >
                <p className="font-medium">Remplacer le dossier du serveur par cette sauvegarde du {when} ?</p>
                <p className="text-muted-foreground">
                  Tout ce qui a changé depuis sera remplacé. Le dossier actuel est d'abord sauvegardé (« Avant
                  restauration ») ; server.jar et les journaux sont gardés.
                </p>
              </ConfirmByName>
            )}
            {asked === "delete" && (
              <DeletePanel
                backup={backup}
                pending={busy}
                onConfirm={() => {
                  onDelete(backup);
                }}
                onCancel={() => {
                  onAsk(null);
                }}
              />
            )}
          </li>
        );
      })}
    </ul>
  );
}
