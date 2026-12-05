import { CheckCircle2, CircleAlert, Loader2 } from "lucide-react";
import { useId, useState } from "react";

import { codeMessage } from "@/api/client";
import type { BackupJob, BackupSchedule } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { Input, NativeSelect } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { INTERVALS, MAX_KEPT, PHASE_LABELS, isActive, jobPercent } from "@/features/servers/backups/backupLabels";
import { formatBytes, formatTime } from "@/lib/format";

/** The operation in progress, or how the last one ended. */
export function JobStatus({ job }: { job: BackupJob }) {
  const restore = job.operation === "restore";
  if (isActive(job)) {
    const percent = jobPercent(job);
    return (
      <div className="space-y-2 rounded-md border p-3" role="status" aria-label="Opération en cours">
        <p className="flex items-center gap-2 text-sm font-medium">
          <Loader2 className="size-4 animate-spin text-primary" aria-hidden />
          {restore ? "Restauration" : "Sauvegarde"} : {PHASE_LABELS[job.phase]}
        </p>
        {restore && job.phase === "archiving" && (
          <p className="text-xs text-muted-foreground">Sauvegarde du dossier actuel avant de le remplacer.</p>
        )}
        {percent !== undefined && (
          <>
            <Progress value={percent} aria-label="Progression" />
            <p className="text-xs text-muted-foreground tabular-nums">
              {formatBytes(job.done_bytes)} sur {formatBytes(job.total_bytes)}
            </p>
          </>
        )}
      </div>
    );
  }
  const at = formatTime(new Date(job.started_at));
  if (job.phase === "done") {
    return (
      <p className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
        <CheckCircle2 className="size-4 text-primary" aria-hidden />
        {restore ? "Restauration terminée" : "Sauvegarde terminée"} (lancée à {at}).
      </p>
    );
  }
  const reason =
    job.phase === "cancelled"
      ? "MineControl s'est arrêté pendant l'opération."
      : codeMessage(job.error_code ?? "", job.error_message ?? "Erreur inconnue.");
  return (
    <p className="flex items-start gap-2 text-sm text-destructive" role="alert">
      <CircleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
      <span>
        {restore ? "Restauration" : "Sauvegarde"} de {at} {job.phase === "cancelled" ? "interrompue" : "en échec"} :{" "}
        {reason}
        {restore && " Le dossier du serveur n'a pas été remplacé."}
      </span>
    </p>
  );
}

/** "Sauvegarder maintenant", with an optional label. */
export function BackupNow({
  blocker,
  running,
  pending,
  onBackup,
}: {
  blocker: string | null;
  running: boolean;
  pending: boolean;
  onBackup: (label: string | null) => void;
}) {
  const id = useId();
  const [label, setLabel] = useState("");
  return (
    <form
      className="space-y-1.5"
      onSubmit={(event) => {
        event.preventDefault();
        onBackup(label.trim() || null);
        setLabel("");
      }}
    >
      <Label htmlFor={id}>Libellé (facultatif)</Label>
      <div className="flex flex-wrap gap-2">
        <Input
          id={id}
          className="min-w-0 flex-1"
          value={label}
          maxLength={100}
          placeholder="Avant la mise à jour…"
          autoComplete="off"
          onChange={(event) => {
            setLabel(event.target.value);
          }}
        />
        <Button type="submit" disabled={blocker !== null || pending}>
          Sauvegarder maintenant
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">
        {blocker ??
          (running
            ? "Le serveur enregistre d'abord ses mondes ; les joueurs peuvent continuer à jouer."
            : "Copie du dossier du serveur, sans server.jar ni les journaux.")}
      </p>
    </form>
  );
}

/** Interval and number of automatic backups kept. */
export function ScheduleForm({
  schedule,
  pending,
  onSave,
}: {
  schedule: BackupSchedule;
  pending: boolean;
  onSave: (schedule: BackupSchedule) => void;
}) {
  const intervalId = useId();
  const keepId = useId();
  const [interval, setIntervalHours] = useState(schedule.interval_hours === null ? "" : String(schedule.interval_hours));
  const [keep, setKeep] = useState(String(schedule.keep));
  const keepNumber = Number(keep);
  const keepValid = Number.isInteger(keepNumber) && keepNumber >= 1 && keepNumber <= MAX_KEPT;
  const changed = interval !== (schedule.interval_hours === null ? "" : String(schedule.interval_hours)) || keepNumber !== schedule.keep;
  return (
    <form
      className="space-y-3"
      aria-label="Sauvegardes automatiques"
      onSubmit={(event) => {
        event.preventDefault();
        if (keepValid) onSave({ interval_hours: interval === "" ? null : Number(interval), keep: keepNumber });
      }}
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor={intervalId}>Fréquence</Label>
          <NativeSelect
            id={intervalId}
            value={interval}
            onChange={(event) => {
              setIntervalHours(event.target.value);
            }}
          >
            <option value="">Désactivées</option>
            {INTERVALS.map((hours) => (
              <option key={hours} value={String(hours)}>
                Toutes les {hours} h
              </option>
            ))}
          </NativeSelect>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor={keepId}>Nombre à garder</Label>
          <Input
            id={keepId}
            type="number"
            inputMode="numeric"
            min={1}
            max={MAX_KEPT}
            value={keep}
            disabled={interval === ""}
            aria-invalid={!keepValid}
            onChange={(event) => {
              setKeep(event.target.value);
            }}
          />
        </div>
      </div>
      <p className="text-xs text-muted-foreground">
        Seulement si le serveur a tourné depuis la dernière sauvegarde, et pendant que MineControl est ouvert. Les
        plus anciennes sauvegardes automatiques sont supprimées ; les manuelles jamais.
      </p>
      {!keepValid && <p className="text-xs text-destructive">Entre 1 et {MAX_KEPT}.</p>}
      <Button type="submit" variant="secondary" size="sm" disabled={!changed || !keepValid || pending}>
        Enregistrer
      </Button>
    </form>
  );
}
