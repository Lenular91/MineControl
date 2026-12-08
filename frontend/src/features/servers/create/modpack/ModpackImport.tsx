import { FileArchive, Upload } from "lucide-react";
import { useId, useState } from "react";

import { useUploadModpack, type ModpackPreview } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { formatBytes } from "@/lib/format";

/** A .mrpack from the user's disk, sent to the backend that reads and checks it. */
export function ModpackImport({ onChosen }: { onChosen: (preview: ModpackPreview) => void }) {
  const inputId = useId();
  const upload = useUploadModpack();
  const [sent, setSent] = useState<{ done: number; total: number } | null>(null);

  const send = (file: File) => {
    setSent({ done: 0, total: file.size });
    upload.mutate(
      {
        file,
        onProgress: (done, total) => {
          setSent({ done, total });
        },
      },
      {
        onSuccess: onChosen,
        onSettled: () => {
          setSent(null);
        },
      },
    );
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed p-6 text-center">
        <FileArchive className="size-8 text-muted-foreground" aria-hidden />
        <div className="space-y-1">
          <p className="text-sm font-medium">Un fichier .mrpack (format Modrinth)</p>
          <p className="text-xs text-muted-foreground">
            Exporté depuis la Modrinth App, Prism Launcher ou téléchargé sur Modrinth. Modpacks Fabric, NeoForge
            et Forge (Minecraft 1.13 et plus pour Forge).
          </p>
        </div>
        <input
          id={inputId}
          type="file"
          accept=".mrpack"
          className="sr-only"
          disabled={upload.isPending}
          onChange={(event) => {
            const file = event.target.files?.[0];
            event.target.value = ""; // the same file can be chosen again
            if (file) send(file);
          }}
        />
        <Button asChild variant="outline" disabled={upload.isPending}>
          <label htmlFor={inputId} className="cursor-pointer">
            <Upload />
            Choisir un fichier…
          </label>
        </Button>
      </div>
      {sent && (
        <div className="space-y-2" role="status">
          <div className="flex justify-between gap-2 text-sm">
            <span className="font-medium">
              {sent.done < sent.total ? "Envoi…" : "Lecture et vérification du modpack…"}
            </span>
            <span className="text-muted-foreground tabular-nums">
              {formatBytes(sent.done)} / {formatBytes(sent.total)}
            </span>
          </div>
          <Progress
            value={sent.total > 0 ? Math.round((sent.done / sent.total) * 100) : 0}
            aria-label="Envoi du modpack"
          />
        </div>
      )}
      {upload.isError && <ErrorState title="Ce modpack ne peut pas être utilisé" error={upload.error} />}
    </div>
  );
}
