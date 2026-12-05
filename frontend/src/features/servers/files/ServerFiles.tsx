import { FolderOpen, Info } from "lucide-react";
import { useState, type ReactNode } from "react";

import { ApiError, errorMessage } from "@/api/client";
import {
  useCreateFolder,
  useDeleteEntry,
  useRenameEntry,
  useServerFiles,
  useUploadFile,
  useWriteFile,
  type ServerItem,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { FileEditor } from "@/features/servers/files/FileEditor";
import { FileList, type EntryAction } from "@/features/servers/files/FileList";
import { joinPath, parentOf } from "@/features/servers/files/filePaths";
import {
  Breadcrumb,
  NewEntryForm,
  ToolbarActions,
  UploadStatus,
  type Creating,
  type UploadProgress,
} from "@/features/servers/files/FileToolbar";
import { cn } from "@/lib/utils";

function ReplacePrompt({ name, onReplace, onCancel }: { name: string; onReplace: () => void; onCancel: () => void }) {
  return (
    <div
      role="group"
      aria-label="Remplacer le fichier"
      className="flex flex-wrap items-center gap-2 rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-sm"
    >
      <span className="min-w-0 flex-1">« {name} » existe déjà dans ce dossier. Le remplacer ?</span>
      <Button type="button" variant="ghost" size="sm" onClick={onCancel}>
        Annuler
      </Button>
      <Button type="button" variant="destructive" size="sm" onClick={onReplace}>
        Remplacer
      </Button>
    </div>
  );
}

function FileBrowser({ server }: { server: ServerItem }) {
  const [path, setPath] = useState("");
  const [opened, setOpened] = useState<string | null>(null);
  const [action, setAction] = useState<EntryAction>(null);
  const [creating, setCreating] = useState<Creating>(null);
  const [progress, setProgress] = useState<UploadProgress | null>(null);
  const [replace, setReplace] = useState<File | null>(null);
  const files = useServerFiles(server.id, path);
  const createFolder = useCreateFolder(server.id);
  const createFile = useWriteFile(server.id);
  const rename = useRenameEntry(server.id);
  const remove = useDeleteEntry(server.id);
  const upload = useUploadFile(server.id);
  const mutations = [createFolder, createFile, rename, remove, upload];
  const busy = mutations.some((mutation) => mutation.isPending);
  const failure = mutations.find((mutation) => mutation.error)?.error;

  const reset = () => {
    for (const mutation of mutations) mutation.reset();
    setAction(null);
    setCreating(null);
    setReplace(null);
  };
  const open = (next: string) => {
    reset();
    setPath(next);
  };
  const send = (file: File, overwrite: boolean) => {
    reset();
    setProgress({ name: file.name, sent: 0, total: file.size });
    upload.mutate(
      {
        folder: path,
        file,
        overwrite,
        onProgress: (sent, total) => {
          setProgress({ name: file.name, sent, total });
        },
      },
      {
        onError: (error) => {
          if (error instanceof ApiError && error.code === "file_exists") {
            upload.reset();
            setReplace(file);
          }
        },
        onSettled: () => {
          setProgress(null);
        },
      },
    );
  };

  let listing: ReactNode;
  if (files.isPending) {
    listing = (
      <div className="space-y-2" aria-busy="true" aria-label="Chargement">
        <Skeleton className="h-9 w-full" />
        <Skeleton className="h-9 w-full" />
        <Skeleton className="h-9 w-full" />
      </div>
    );
  } else if (!files.data) {
    const gone = files.error instanceof ApiError && files.error.code === "file_not_found" && path !== "";
    listing = (
      <ErrorState
        title={gone ? "Ce dossier n'existe plus" : "Impossible de lister ce dossier"}
        error={files.error}
        onRetry={() => {
          if (gone) open(parentOf(path));
          else void files.refetch();
        }}
      />
    );
  } else {
    listing = (
      <div className="space-y-2">
        <FileList
          serverId={server.id}
          entries={files.data.entries}
          opened={opened}
          action={action}
          pending={busy}
          onOpenFolder={open}
          onOpenFile={(next) => {
            reset();
            setOpened(next);
          }}
          onAction={(next) => {
            reset();
            setAction(next);
          }}
          onRename={(entry, name) => {
            rename.mutate(
              { path: entry.path, new_name: name },
              {
                onSuccess: () => {
                  setAction(null);
                  if (opened === entry.path) setOpened(joinPath(parentOf(entry.path), name));
                },
              },
            );
          }}
          onDelete={(entry) => {
            remove.mutate(
              { path: entry.path, name: entry.name },
              {
                onSuccess: () => {
                  setAction(null);
                  if (opened !== null && (opened === entry.path || opened.startsWith(`${entry.path}/`))) setOpened(null);
                },
              },
            );
          }}
        />
        {files.data.truncated && (
          <p className="text-xs text-muted-foreground">
            Ce dossier contient trop d'éléments : seuls les {String(files.data.entries.length)} premiers sont affichés.
          </p>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {server.status !== "stopped" && (
        <p className="flex items-start gap-2 rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-sm" role="status">
          <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
          <span>
            Le serveur est en marche : ses mondes sont en lecture seule, et les autres changements seront pris en compte
            à son prochain démarrage.
          </span>
        </p>
      )}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Breadcrumb path={path} onOpen={open} />
        <ToolbarActions
          disabled={busy || files.data === undefined}
          fetching={files.isFetching}
          onRefresh={() => void files.refetch()}
          onCreate={(kind) => {
            reset();
            setCreating(kind);
          }}
          onUpload={(file) => {
            send(file, false);
          }}
        />
      </div>
      {creating && (
        <NewEntryForm
          key={creating}
          kind={creating}
          pending={busy}
          onCancel={() => {
            setCreating(null);
          }}
          onCreate={(name) => {
            const target = joinPath(path, name);
            if (creating === "folder") {
              createFolder.mutate(target, { onSuccess: () => { setCreating(null); } });
            } else {
              createFile.mutate(
                { path: target, content: "", base_version: null },
                {
                  onSuccess: () => {
                    setCreating(null);
                    setOpened(target);
                  },
                },
              );
            }
          }}
        />
      )}
      {progress && <UploadStatus upload={progress} />}
      {replace && (
        <ReplacePrompt
          name={replace.name}
          onCancel={() => {
            setReplace(null);
          }}
          onReplace={() => {
            send(replace, true);
          }}
        />
      )}
      {failure && (
        <p className="text-sm text-destructive" role="alert">
          {errorMessage(failure)}
        </p>
      )}
      <div className={cn("grid items-start gap-6", opened && "xl:grid-cols-2")}>
        <div className="min-w-0">{listing}</div>
        {opened && (
          <FileEditor
            key={opened}
            serverId={server.id}
            path={opened}
            onClose={() => {
              setOpened(null);
            }}
          />
        )}
      </div>
    </div>
  );
}

/** The server's folder: browse, edit text files, send, rename and delete files. */
export function ServerFiles({ server }: { server: ServerItem }) {
  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <FolderOpen className="size-4 text-primary" aria-hidden />
          Fichiers
        </CardTitle>
        <CardDescription>
          Le dossier du serveur. server.jar, eula.txt et server.properties se gèrent depuis leurs propres écrans.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {server.install_state === "installed" ? (
          <FileBrowser server={server} />
        ) : (
          <p className="text-sm text-muted-foreground">Les fichiers seront disponibles une fois le serveur installé.</p>
        )}
      </CardContent>
    </Card>
  );
}
