import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson } from "@/api/client";
import { type components } from "@/api/schema";

import { useServersChanged } from "./servers";

export type BackupList = components["schemas"]["BackupListResponse"];
export type BackupItem = components["schemas"]["BackupResponse"];
export type BackupJob = components["schemas"]["BackupJobResponse"];
export type BackupSchedule = components["schemas"]["BackupScheduleResponse"];

const BACKUP_JOB_REFRESH_MS = 1_000;
const BACKUPS_REFRESH_MS = 15_000; // automatic backups appear on their own

function serverBackupsKey(serverId: string) {
  return ["server-backups", serverId];
}

function jobActive(list: BackupList | undefined): boolean {
  const phase = list?.job?.phase;
  return phase === "queued" || phase === "saving" || phase === "archiving" || phase === "restoring";
}

/** Backups of a server, followed closely while one is being made or restored. */
export function useServerBackups(serverId: string) {
  const queryClient = useQueryClient();
  const changed = useServersChanged();
  return useQuery({
    queryKey: serverBackupsKey(serverId),
    queryFn: async ({ signal }) => {
      const before = queryClient.getQueryData<BackupList>(serverBackupsKey(serverId));
      const list = await getJson<BackupList>(`/api/v1/servers/${serverId}/backups`, signal);
      if (jobActive(before) && !jobActive(list)) changed(); // events, and a restored server
      if (list.job?.operation === "restore" && !jobActive(list) &&
          (jobActive(before) || before?.job?.started_at !== list.job.started_at)) {
        void queryClient.invalidateQueries({ queryKey: ["fallen-kingdom", serverId] });
        void queryClient.invalidateQueries({ queryKey: ["server-worlds", serverId] });
        void queryClient.invalidateQueries({ queryKey: ["fk-terrain", serverId] });
        void queryClient.invalidateQueries({ queryKey: ["fk-module", serverId] });
      }
      return list;
    },
    refetchInterval: (query) => (jobActive(query.state.data) ? BACKUP_JOB_REFRESH_MS : BACKUPS_REFRESH_MS),
  });
}

function useBackupsChanged(serverId: string) {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: serverBackupsKey(serverId) });
    void queryClient.invalidateQueries({ queryKey: ["events"] });
  };
}

/** Starts a backup; a running server first saves its worlds. */
export function useCreateBackup(serverId: string) {
  const changed = useBackupsChanged(serverId);
  return useMutation({
    mutationFn: (label: string | null) =>
      sendJson<BackupJob>("POST", `/api/v1/servers/${serverId}/backups`, { label }),
    onSuccess: changed,
  });
}

/** Replaces the stopped server's folder by a backup: confirmed by its name. */
export function useRestoreBackup(serverId: string) {
  const changed = useBackupsChanged(serverId);
  return useMutation({
    mutationFn: ({ backupId, confirm }: { backupId: string; confirm: string }) =>
      sendJson<BackupJob>(
        "POST",
        `/api/v1/servers/${serverId}/backups/${backupId}/restore?confirm=${encodeURIComponent(confirm)}`,
      ),
    onSuccess: changed,
  });
}

/** Deletes a backup and its archive. */
export function useDeleteBackup(serverId: string) {
  const changed = useBackupsChanged(serverId);
  return useMutation({
    mutationFn: (backupId: string) =>
      sendJson("DELETE", `/api/v1/servers/${serverId}/backups/${backupId}?confirm=${backupId}`),
    onSuccess: changed,
  });
}

export function useSetBackupSchedule(serverId: string) {
  const changed = useBackupsChanged(serverId);
  return useMutation({
    mutationFn: (schedule: BackupSchedule) =>
      sendJson<BackupSchedule>("PUT", `/api/v1/servers/${serverId}/backups/schedule`, schedule),
    onSuccess: changed,
  });
}

export function backupDownloadUrl(serverId: string, backupId: string): string {
  return `/api/v1/servers/${serverId}/backups/${backupId}/download`;
}
