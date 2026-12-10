import { ArrowRight, CircleCheck, FileArchive, Upload } from "lucide-react";
import { useId, useState } from "react";
import { Link } from "react-router";

import { ApiError } from "@/api/client";
import { useImportJob, useImportServer, type ImportAdjustment } from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { formatBytes } from "@/lib/format";

const PHASES: Record<string, string> = {
  checking: "Vérification…",
  installing: "Installation du serveur…",
  restoring: "Restauration du monde…",
};

function adjustmentText(adjustment: ImportAdjustment): string {
  switch (adjustment.field) {
    case "name":
      return `Nom changé en « ${adjustment.after} » (déjà pris)`;
    case "port":
      return `Port changé en ${adjustment.after} (déjà pris)`;
    case "memory":
      return `Mémoire ramenée à ${adjustment.after} Mo (ce PC en a moins)`;
  }
}

function Step({ label, done, total }: { label: string; done: number; total: number }) {
  return (
    <div className="space-y-2" role="status">
      <div className="flex justify-between gap-2 text-sm">
        <span className="font-medium">{label}</span>
        {total > 0 && (
          <span className="text-muted-foreground tabular-nums">
            {formatBytes(done)} / {formatBytes(total)}
          </span>
        )}
      </div>
      <Progress value={total > 0 ? Math.round((done / total) * 100) : 0} aria-label={label} />
    </div>
  );
}

/** Imports a server exported by MineControl, as a new server (ADR 0035). */
export function ImportDialog({ onClose }: { onClose: () => void }) {
  const inputId = useId();
  const upload = useImportServer();
  const [sent, setSent] = useState<{ done: number; total: number } | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);
  const job = useImportJob(jobId).data;
  const running = upload.isPending || (jobId !== null && job?.phase !== "done" && job?.phase !== "failed");

  const send = (file: File) => {
    setJobId(null);
    setSent({ done: 0, total: file.size });
    upload.mutate(
      {
        file,
        onProgress: (done, total) => {
          setSent({ done, total });
        },
      },
      {
        onSuccess: (started) => {
          setJobId(started.job_id);
        },
        onSettled: () => {
          setSent(null);
        },
      },
    );
  };

  const failed =
    job?.phase === "failed" ? new ApiError(0, job.error_code ?? "import_failed", job.error_message ?? "") : null;

  return (
    <div role="group" aria-label="Importer un serveur" className="space-y-4 rounded-lg border p-4">
      <div className="flex items-start gap-2">
        <FileArchive className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />
        <div className="space-y-1">
          <p className="text-sm font-medium">Importer un serveur</p>
          <p className="text-sm text-muted-foreground">
            Choisissez un fichier .minecontrol.zip exporté depuis MineControl. Le serveur est ajouté avec son
            monde, ses réglages, ses sauvegardes et l'historique de ses statistiques.
          </p>
        </div>
      </div>

      {sent && <Step label="Envoi du fichier…" done={sent.done} total={sent.total} />}
      {job && PHASES[job.phase] && (
        <Step label={PHASES[job.phase] ?? ""} done={job.done_bytes} total={job.phase === "checking" ? job.total_bytes : 0} />
      )}
      {job?.phase === "done" && (
        <div className="space-y-2" role="status">
          <p className="flex items-start gap-2 text-sm font-medium">
            <CircleCheck className="mt-0.5 size-4 shrink-0 text-success" aria-hidden />
            Serveur importé. Acceptez le CLUF Minecraft avant de le démarrer.
          </p>
          {job.adjustments.length > 0 && (
            <ul className="list-disc space-y-1 pl-6 text-sm text-muted-foreground">
              {job.adjustments.map((adjustment) => (
                <li key={adjustment.field}>{adjustmentText(adjustment)}</li>
              ))}
            </ul>
          )}
        </div>
      )}
      {failed && <ErrorState title="Import impossible" error={failed} />}
      {upload.isError && <ErrorState title="Envoi impossible" error={upload.error} />}

      <div className="flex flex-wrap items-center justify-end gap-2">
        <Button type="button" variant="ghost" size="sm" disabled={running} onClick={onClose}>
          Fermer
        </Button>
        <input
          id={inputId}
          type="file"
          accept=".zip"
          className="sr-only"
          disabled={running}
          onChange={(event) => {
            const file = event.target.files?.[0];
            event.target.value = ""; // the same file can be chosen again
            if (file) send(file);
          }}
        />
        {job?.phase === "done" && job.server_id ? (
          <Button asChild size="sm">
            <Link to={`/servers/${job.server_id}`}>
              Ouvrir le serveur
              <ArrowRight />
            </Link>
          </Button>
        ) : (
          <Button asChild size="sm" variant="outline" disabled={running}>
            <label htmlFor={inputId} className="cursor-pointer">
              <Upload />
              Choisir un fichier…
            </label>
          </Button>
        )}
      </div>
    </div>
  );
}
