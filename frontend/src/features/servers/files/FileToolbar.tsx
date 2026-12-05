import { ChevronRight, FilePlus, FolderPlus, RefreshCw, Upload } from "lucide-react";
import { useId, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { crumbs, nameError } from "@/features/servers/files/filePaths";
import { formatBytes } from "@/lib/format";

export type Creating = "folder" | "file" | null;

export interface UploadProgress {
  name: string;
  sent: number;
  total: number;
}

/** Where we are: the server folder, then each folder down to the current one. */
export function Breadcrumb({ path, onOpen }: { path: string; onOpen: (path: string) => void }) {
  const items = crumbs(path);
  return (
    <nav aria-label="Emplacement" className="min-w-0">
      <ol className="flex flex-wrap items-center gap-0.5 text-sm">
        {items.map((item, index) => {
          const last = index === items.length - 1;
          return (
            <li key={item.path} className="flex min-w-0 items-center gap-0.5">
              {index > 0 && <ChevronRight className="size-3.5 shrink-0 text-muted-foreground" aria-hidden />}
              {last ? (
                <span className="truncate px-1.5 font-medium" aria-current="location">
                  {item.name}
                </span>
              ) : (
                <button
                  type="button"
                  className="truncate rounded px-1.5 text-muted-foreground hover:text-foreground hover:underline"
                  onClick={() => {
                    onOpen(item.path);
                  }}
                >
                  {item.name}
                </button>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

export function NewEntryForm({
  kind,
  pending,
  onCreate,
  onCancel,
}: {
  kind: "folder" | "file";
  pending: boolean;
  onCreate: (name: string) => void;
  onCancel: () => void;
}) {
  const id = useId();
  const [name, setName] = useState("");
  const [tried, setTried] = useState(false);
  const error = nameError(name.trim());
  const label = kind === "folder" ? "Nom du nouveau dossier" : "Nom du nouveau fichier";
  return (
    <form
      aria-label={label}
      className="flex flex-wrap items-start gap-2 rounded-md border border-dashed p-3"
      onSubmit={(event) => {
        event.preventDefault();
        setTried(true);
        if (error === null) onCreate(name.trim());
      }}
    >
      <div className="min-w-0 flex-1 space-y-1">
        <label htmlFor={id} className="sr-only">
          {label}
        </label>
        <Input
          id={id}
          value={name}
          autoFocus
          autoComplete="off"
          placeholder={kind === "folder" ? "plugins" : "notes.txt"}
          aria-invalid={tried && error !== null}
          onChange={(event) => {
            setName(event.target.value);
          }}
        />
        {tried && error && <p className="text-xs text-destructive">{error}</p>}
      </div>
      <Button type="button" variant="ghost" size="sm" disabled={pending} onClick={onCancel}>
        Annuler
      </Button>
      <Button type="submit" size="sm" disabled={pending}>
        Créer
      </Button>
    </form>
  );
}

interface ToolbarActionsProps {
  disabled: boolean;
  fetching: boolean;
  onRefresh: () => void;
  onCreate: (kind: "folder" | "file") => void;
  onUpload: (file: File) => void;
}

export function ToolbarActions({ disabled, fetching, onRefresh, onCreate, onUpload }: ToolbarActionsProps) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <div className="flex flex-wrap gap-1">
      <Button variant="ghost" size="sm" disabled={fetching} onClick={onRefresh} aria-label="Actualiser">
        <RefreshCw className={fetching ? "animate-spin" : undefined} />
      </Button>
      <Button
        variant="ghost"
        size="sm"
        disabled={disabled}
        onClick={() => {
          onCreate("folder");
        }}
      >
        <FolderPlus />
        Nouveau dossier
      </Button>
      <Button
        variant="ghost"
        size="sm"
        disabled={disabled}
        onClick={() => {
          onCreate("file");
        }}
      >
        <FilePlus />
        Nouveau fichier
      </Button>
      <Button
        variant="secondary"
        size="sm"
        disabled={disabled}
        onClick={() => {
          input.current?.click();
        }}
      >
        <Upload />
        Envoyer un fichier
      </Button>
      <input
        ref={input}
        type="file"
        className="hidden"
        aria-label="Fichier à envoyer"
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = ""; // the same file can be chosen again
          if (file) onUpload(file);
        }}
      />
    </div>
  );
}

export function UploadStatus({ upload }: { upload: UploadProgress }) {
  const percent = upload.total > 0 ? Math.round((upload.sent / upload.total) * 100) : 0;
  return (
    <div className="space-y-2 rounded-md border p-3" role="status" aria-label="Envoi en cours">
      <p className="truncate text-sm">Envoi de « {upload.name} »…</p>
      <Progress value={percent} aria-label="Progression de l'envoi" />
      <p className="text-xs text-muted-foreground tabular-nums">
        {formatBytes(upload.sent)} sur {formatBytes(upload.total)}
      </p>
    </div>
  );
}
