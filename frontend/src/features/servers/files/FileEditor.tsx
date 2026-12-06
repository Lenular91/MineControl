import { FileText, RefreshCw, X } from "lucide-react";
import { useState } from "react";

import { ApiError, errorMessage } from "@/api/client";
import { useFileContent, useWriteFile, type FileContent } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { formatBytes } from "@/lib/format";

const ENCODING_LABELS: Record<FileContent["encoding"], string> = {
  "utf-8": "UTF-8",
  "utf-8-sig": "UTF-8 avec BOM",
  "latin-1": "Latin-1",
};

interface EditorFormProps {
  serverId: string;
  file: FileContent;
  /** Just saved from here: the form is new (keyed by version), the message is not. */
  saved: boolean;
  onSaved: (version: string) => void;
  onReload: () => void;
  onClose: () => void;
}

function EditorForm({ serverId, file, saved, onSaved, onReload, onClose }: EditorFormProps) {
  const write = useWriteFile(serverId);
  const [text, setText] = useState(file.content);
  const dirty = text !== file.content;
  const changed = write.error instanceof ApiError && write.error.code === "file_changed";

  return (
    <form
      className="space-y-3"
      aria-label={`Modifier ${file.path}`}
      onSubmit={(event) => {
        event.preventDefault();
        if (!dirty) return;
        write.mutate(
          { path: file.path, content: text, base_version: file.version },
          {
            onSuccess: (next) => {
              onSaved(next.version);
            },
          },
        );
      }}
    >
      <textarea
        className="h-[26rem] w-full resize-y rounded-md border border-input-border bg-transparent p-3 font-mono text-xs leading-relaxed outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring dark:bg-input/30"
        value={text}
        spellCheck={false}
        wrap="off"
        aria-label={`Contenu de ${file.path}`}
        disabled={write.isPending}
        onChange={(event) => {
          setText(event.target.value);
          write.reset();
        }}
      />
      <p className="text-xs text-muted-foreground tabular-nums">
        {formatBytes(file.size)} · {ENCODING_LABELS[file.encoding]} · fins de ligne {file.crlf ? "Windows" : "Unix"}
      </p>
      {write.error ? (
        <div className="flex flex-wrap items-center gap-2 text-sm text-destructive" role="alert">
          {errorMessage(write.error)}
          {changed && (
            <Button type="button" variant="outline" size="sm" onClick={onReload}>
              <RefreshCw />
              Recharger (vos changements seront perdus)
            </Button>
          )}
        </div>
      ) : (
        saved &&
        !dirty && (
          <p className="text-sm text-muted-foreground" role="status">
            Fichier enregistré.
          </p>
        )
      )}
      <div className="flex flex-wrap justify-end gap-2">
        <Button type="button" variant="ghost" disabled={write.isPending} onClick={onClose}>
          {dirty ? "Fermer sans enregistrer" : "Fermer"}
        </Button>
        <Button type="submit" disabled={!dirty || write.isPending}>
          Enregistrer
        </Button>
      </div>
    </form>
  );
}

/** A text file of the server, edited in place; saved only over the version that was read. */
export function FileEditor({ serverId, path, onClose }: { serverId: string; path: string; onClose: () => void }) {
  const content = useFileContent(serverId, path);
  const [savedVersion, setSavedVersion] = useState<string | null>(null);
  const [reloads, setReloads] = useState(0); // a reload always starts over from the file
  return (
    <section aria-label="Éditeur" className="min-w-0 space-y-3">
      <div className="flex items-center gap-2">
        <FileText className="size-4 shrink-0 text-primary" aria-hidden />
        <h3 className="min-w-0 flex-1 truncate font-mono text-sm" title={path}>
          {path}
        </h3>
        <Button variant="ghost" size="icon" aria-label="Fermer l'éditeur" onClick={onClose}>
          <X />
        </Button>
      </div>
      {content.isPending ? (
        <Skeleton className="h-[26rem] w-full" aria-label="Chargement" />
      ) : !content.data ? (
        <ErrorState title="Impossible d'ouvrir ce fichier" error={content.error} onRetry={() => void content.refetch()} />
      ) : (
        <EditorForm
          key={`${content.data.version}-${String(reloads)}`}
          serverId={serverId}
          file={content.data}
          saved={savedVersion === content.data.version}
          onSaved={setSavedVersion}
          onReload={() => {
            void content.refetch().then(() => {
              setReloads((count) => count + 1);
            });
          }}
          onClose={onClose}
        />
      )}
    </section>
  );
}
