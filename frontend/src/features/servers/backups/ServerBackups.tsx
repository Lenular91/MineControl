import { Archive } from "lucide-react";
import { useState, type ReactNode } from "react";

import { errorMessage } from "@/api/client";
import {
  useCreateBackup,
  useDeleteBackup,
  useRestoreBackup,
  useServerBackups,
  useSetBackupSchedule,
  type ServerItem,
} from "@/api/queries";
import { ErrorState } from "@/components/states/ErrorState";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import { BackupList, type Pending } from "@/features/servers/backups/BackupList";
import { BackupNow, JobStatus, ScheduleForm } from "@/features/servers/backups/BackupParts";
import { backupBlocker, isActive, restoreBlocker } from "@/features/servers/backups/backupLabels";
import { formatBytes } from "@/lib/format";

/** A server's backups: make one, schedule them, restore or delete them. */
export function ServerBackups({ server }: { server: ServerItem }) {
  const backups = useServerBackups(server.id);
  const create = useCreateBackup(server.id);
  const restore = useRestoreBackup(server.id);
  const remove = useDeleteBackup(server.id);
  const schedule = useSetBackupSchedule(server.id);
  const [pending, setPending] = useState<Pending>(null);
  const mutations = [create, restore, remove, schedule];
  const busy = mutations.some((mutation) => mutation.isPending);
  const failure = mutations.find((mutation) => mutation.error)?.error;

  const ask = (next: Pending) => {
    for (const mutation of mutations) mutation.reset();
    setPending(next);
  };

  let content: ReactNode;
  if (backups.isPending) {
    content = (
      <div className="space-y-3" aria-busy="true" aria-label="Chargement">
        <Skeleton className="h-10 w-full" />
        <Skeleton className="h-24 w-full" />
      </div>
    );
  } else if (!backups.data) {
    content = (
      <ErrorState
        title="Impossible de charger les sauvegardes"
        error={backups.error}
        onRetry={() => void backups.refetch()}
      />
    );
  } else {
    const { items, job, total_bytes: totalBytes } = backups.data;
    const active = isActive(job);
    content = (
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="min-w-0 space-y-4">
          {job && <JobStatus job={job} />}
          {failure && (
            <p className="text-sm text-destructive" role="alert">
              {errorMessage(failure)}
            </p>
          )}
          <BackupList
            server={server}
            backups={items}
            restoreBlocked={restoreBlocker(server, job)}
            locked={active || busy}
            pending={pending}
            busy={busy}
            failure={failure}
            onAsk={ask}
            onRestore={(backup, confirm) => {
              restore.mutate({ backupId: backup.id, confirm }, { onSuccess: () => { setPending(null); } });
            }}
            onDelete={(backup) => {
              remove.mutate(backup.id, { onSuccess: () => { setPending(null); } });
            }}
          />
        </div>
        <div className="order-first space-y-5 lg:order-none">
          <BackupNow
            blocker={backupBlocker(server, job)}
            running={server.status === "running"}
            pending={busy}
            onBackup={(label) => {
              ask(null);
              create.mutate(label);
            }}
          />
          <Separator />
          <section aria-label="Sauvegardes automatiques" className="space-y-3">
            <h3 className="text-sm font-medium">Sauvegardes automatiques</h3>
            <ScheduleForm
              key={`${String(backups.data.schedule.interval_hours)}-${String(backups.data.schedule.keep)}`}
              schedule={backups.data.schedule}
              pending={schedule.isPending}
              onSave={(next) => {
                ask(null);
                schedule.mutate(next);
              }}
            />
          </section>
        </div>
        {items.length > 0 && (
          <p className="text-xs text-muted-foreground lg:col-span-2 tabular-nums">
            {String(items.length)} sauvegarde{items.length > 1 ? "s" : ""}, {formatBytes(totalBytes)} au total.
          </p>
        )}
      </div>
    );
  }

  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Archive className="size-4 text-primary" aria-hidden />
          Sauvegardes
        </CardTitle>
        <CardDescription>Archives privées du serveur. Les réglages des plugins peuvent contenir des secrets.</CardDescription>
      </CardHeader>
      <CardContent>{content}</CardContent>
    </Card>
  );
}
