import { Download, File, FileText, Folder, Link2, Pencil, Trash2 } from "lucide-react";
import { useId, useState } from "react";

import { fileDownloadUrl, type FileEntry } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ConfirmDialog } from "@/components/feedback/ConfirmDialog";
import { ConfirmByName } from "@/features/servers/ConfirmByName";
import { isProtected, nameError } from "@/features/servers/files/filePaths";
import { formatBytes, formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";

export type EntryAction = { action: "rename" | "delete"; path: string } | null;

const PROTECTED_HINT = "Géré par MineControl : modifiable depuis ses propres écrans.";

function EntryIcon({ entry }: { entry: FileEntry }) {
  const Icon = entry.kind === "directory" ? Folder : entry.kind === "link" ? Link2 : entry.text ? FileText : File;
  return <Icon className={cn("size-4 shrink-0", entry.kind === "directory" ? "text-primary" : "text-muted-foreground")} aria-hidden />;
}

function RenamePanel({
  entry,
  pending,
  onRename,
  onCancel,
}: {
  entry: FileEntry;
  pending: boolean;
  onRename: (name: string) => void;
  onCancel: () => void;
}) {
  const id = useId();
  const [name, setName] = useState(entry.name);
  const error = nameError(name);
  return (
    <form
      role="group"
      aria-label={`Renommer ${entry.name}`}
      className="flex flex-wrap items-start gap-2 rounded-md border p-3"
      onSubmit={(event) => {
        event.preventDefault();
        if (error === null && name !== entry.name) onRename(name);
      }}
    >
      <div className="min-w-0 flex-1 space-y-1">
        <label htmlFor={id} className="sr-only">
          Nouveau nom
        </label>
        <Input
          id={id}
          value={name}
          autoFocus
          autoComplete="off"
          aria-invalid={error !== null}
          onChange={(event) => {
            setName(event.target.value);
          }}
        />
        {error && <p className="text-xs text-destructive">{error}</p>}
      </div>
      <Button type="button" variant="ghost" size="sm" disabled={pending} onClick={onCancel}>
        Annuler
      </Button>
      <Button type="submit" size="sm" disabled={pending || error !== null || name === entry.name}>
        Renommer
      </Button>
    </form>
  );
}

function DeletePanel({
  entry,
  pending,
  failure,
  onDelete,
  onCancel,
}: {
  entry: FileEntry;
  pending: boolean;
  failure: unknown;
  onDelete: () => void;
  onCancel: () => void;
}) {
  if (entry.kind === "directory") {
    return (
      <ConfirmByName
        title={`Confirmer la suppression de ${entry.name}`}
        name={entry.name}
        confirmLabel="Supprimer le dossier"
        pending={pending}
        failure={failure ? { title: "Suppression impossible", error: failure } : null}
        onConfirm={onDelete}
        onCancel={onCancel}
      >
        <p className="font-medium">Supprimer le dossier « {entry.name} » et tout son contenu ?</p>
        <p className="text-muted-foreground">Rien ne pourra être récupéré, sauf depuis une sauvegarde.</p>
      </ConfirmByName>
    );
  }
  return (
    <ConfirmDialog
      title={`Confirmer la suppression de ${entry.name}`}
      confirmLabel="Supprimer"
      pending={pending}
      failure={failure ? { title: "Suppression impossible", error: failure } : null}
      onConfirm={onDelete}
      onCancel={onCancel}
    >
      <p>Supprimer le fichier « {entry.name} » ? Il ne pourra pas être récupéré, sauf depuis une sauvegarde.</p>
    </ConfirmDialog>
  );
}

interface FileListProps {
  serverId: string;
  entries: FileEntry[];
  opened: string | null;
  action: EntryAction;
  pending: boolean;
  /** Why the last action failed: shown in its confirmation. */
  failure: unknown;
  onOpenFolder: (path: string) => void;
  onOpenFile: (path: string) => void;
  onAction: (action: EntryAction) => void;
  onRename: (entry: FileEntry, name: string) => void;
  onDelete: (entry: FileEntry) => void;
}

/** A folder's entries: folders open, text files open in the editor, every file downloads. */
export function FileList({
  serverId,
  entries,
  opened,
  action,
  pending,
  failure,
  onOpenFolder,
  onOpenFile,
  onAction,
  onRename,
  onDelete,
}: FileListProps) {
  if (entries.length === 0) {
    return <p className="py-6 text-center text-sm text-muted-foreground">Ce dossier est vide.</p>;
  }
  return (
    <ul className="divide-y rounded-md border" aria-label="Fichiers">
      {entries.map((entry) => {
        const locked = isProtected(entry);
        const asked = action?.path === entry.path ? action.action : null;
        const openable = entry.kind === "directory" || (entry.kind === "file" && entry.text);
        return (
          <li key={entry.path} className={cn("space-y-2 px-3 py-2", opened === entry.path && "bg-accent/40")}>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <EntryIcon entry={entry} />
              {openable ? (
                <button
                  type="button"
                  className="min-w-0 flex-1 truncate text-left text-sm hover:text-primary hover:underline focus-visible:underline focus-visible:outline-none"
                  title={entry.name}
                  onClick={() => {
                    if (entry.kind === "directory") onOpenFolder(entry.path);
                    else onOpenFile(entry.path);
                  }}
                >
                  {entry.name}
                </button>
              ) : (
                <span
                  className="min-w-0 flex-1 truncate text-sm"
                  title={entry.kind === "link" ? "Lien ou jonction : MineControl ne le suit pas." : entry.name}
                >
                  {entry.name}
                  {entry.kind === "link" && <span className="ml-2 text-xs text-muted-foreground">lien</span>}
                </span>
              )}
              <span className="w-20 text-right text-xs text-muted-foreground tabular-nums">
                {entry.size === null ? "" : formatBytes(entry.size)}
              </span>
              <span className="hidden w-36 text-xs text-muted-foreground tabular-nums md:inline">
                {entry.modified ? formatDateTime(new Date(entry.modified)) : ""}
              </span>
              <div className="flex gap-0.5">
                {entry.kind === "file" ? (
                  <Button asChild variant="ghost" size="icon" className="size-8">
                    <a href={fileDownloadUrl(serverId, entry.path)} download aria-label={`Télécharger ${entry.name}`}>
                      <Download />
                    </a>
                  </Button>
                ) : (
                  <span className="size-8" aria-hidden />
                )}
                <Button
                  variant="ghost"
                  size="icon"
                  className="size-8"
                  disabled={locked || entry.kind === "link" || pending}
                  title={locked ? PROTECTED_HINT : undefined}
                  aria-label={`Renommer ${entry.name}`}
                  onClick={() => {
                    onAction({ action: "rename", path: entry.path });
                  }}
                >
                  <Pencil />
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  className="size-8"
                  disabled={locked || entry.kind === "link" || pending}
                  title={locked ? PROTECTED_HINT : undefined}
                  aria-label={`Supprimer ${entry.name}`}
                  onClick={() => {
                    onAction({ action: "delete", path: entry.path });
                  }}
                >
                  <Trash2 />
                </Button>
              </div>
            </div>
            {asked === "rename" && (
              <RenamePanel
                entry={entry}
                pending={pending}
                onRename={(name) => {
                  onRename(entry, name);
                }}
                onCancel={() => {
                  onAction(null);
                }}
              />
            )}
            {asked === "delete" && (
              <DeletePanel
                entry={entry}
                pending={pending}
                failure={failure}
                onDelete={() => {
                  onDelete(entry);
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
  );
}
