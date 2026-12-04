import { X } from "lucide-react";
import { useEffect } from "react";

import { codeMessage } from "@/api/client";
import {
  isFinished,
  useCancelJavaInstall,
  useInstallJob,
  useJavaChanged,
  type InstallJob,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { formatBytes } from "@/lib/format";
import { INSTALL_PHASE_LABELS } from "@/lib/labels";

/** Progress of a running installation, polled until it ends. */
export function InstallProgress({ job: initial }: { job: InstallJob }) {
  const { data: job } = useInstallJob(initial);
  const cancel = useCancelJavaInstall();
  const changed = useJavaChanged();
  const finished = isFinished(job);

  useEffect(() => {
    if (finished) changed();
  }, [finished]); // eslint-disable-line react-hooks/exhaustive-deps -- once, when it ends

  if (finished) return null; // the overview takes over once refreshed

  const percent = job.total_bytes > 0 ? Math.round((job.downloaded_bytes / job.total_bytes) * 100) : 0;
  const label = `Installation de Java ${String(job.major)}`;

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-2 text-sm">
        <span className="font-medium">{INSTALL_PHASE_LABELS[job.phase]}…</span>
        <span className="text-muted-foreground tabular-nums">
          {job.total_bytes > 0
            ? `${formatBytes(job.downloaded_bytes)} / ${formatBytes(job.total_bytes)}`
            : "Préparation"}
        </span>
      </div>
      <Progress value={percent} aria-label={label} />
      <Button
        variant="ghost"
        size="sm"
        disabled={cancel.isPending}
        onClick={() => { cancel.mutate(job.id); }}
      >
        <X />
        Annuler
      </Button>
      {cancel.isError && <ErrorState title="Annulation impossible" error={cancel.error} />}
    </div>
  );
}

/** Why the last installation of a version failed. */
export function InstallFailure({ job }: { job: InstallJob }) {
  return (
    <p role="alert" className="text-sm text-destructive">
      Échec de l'installation :{" "}
      {codeMessage(job.error_code ?? "install_failed", job.error_message ?? "erreur inconnue.")}
    </p>
  );
}
