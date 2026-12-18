import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson, uploadFile } from "@/api/client";
import { type components } from "@/api/schema";

export type ExportJob = components["schemas"]["ExportJobResponse"];
export type ImportJob = components["schemas"]["ImportJobResponse"];
export type ImportAdjustment = components["schemas"]["AdjustmentResponse"];

export const TRANSFER_REFRESH_MS = 1_000;

const serverExportKey = (serverId: string) => ["server-export", serverId] as const;

function exportActive(job: ExportJob | null | undefined): boolean {
  return job?.phase === "backing_up" || job?.phase === "packing";
}

/** The server's last export, followed closely while it is being made. */
export function useServerExport(serverId: string) {
  return useQuery({
    queryKey: serverExportKey(serverId),
    queryFn: ({ signal }) => getJson<ExportJob | null>(`/api/v1/servers/${serverId}/export`, signal),
    refetchInterval: (query) => (exportActive(query.state.data) ? TRANSFER_REFRESH_MS : false),
  });
}

/** Exports the server: a fresh backup first, then the file. */
export function useStartExport(serverId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (worldOnly: boolean) =>
      sendJson<ExportJob>("POST", `/api/v1/servers/${serverId}/export${worldOnly ? "?world_only=true" : ""}`),
    onSuccess: (job) => {
      queryClient.setQueryData(serverExportKey(serverId), job);
      void queryClient.invalidateQueries({ queryKey: ["server-backups", serverId] });
      void queryClient.invalidateQueries({ queryKey: ["events"] });
    },
  });
}

export function exportFileUrl(serverId: string, worldOnly: boolean): string {
  return `/api/v1/servers/${serverId}/export/file${worldOnly ? "?world_only=true" : ""}`;
}

export interface ImportRequest {
  file: File;
  onProgress: (sent: number, total: number) => void;
}

/** Sends a .minecontrol.zip; the import then runs in the background. */
export function useImportServer() {
  return useMutation({
    mutationFn: ({ file, onProgress }: ImportRequest) =>
      uploadFile(
        `/api/v1/servers/import?${new URLSearchParams({ size: String(file.size) }).toString()}`,
        file,
        onProgress,
      ) as Promise<ImportJob>,
  });
}

/** An import in progress; the servers are reloaded once it ends. */
export function useImportJob(jobId: string | null) {
  const queryClient = useQueryClient();
  return useQuery({
    queryKey: ["server-import", jobId],
    enabled: jobId !== null,
    queryFn: async ({ signal }) => {
      const job = await getJson<ImportJob>(`/api/v1/servers/import/${jobId ?? ""}`, signal);
      if (job.phase === "done" || job.phase === "failed") {
        void queryClient.invalidateQueries({ queryKey: ["servers"] });
        void queryClient.invalidateQueries({ queryKey: ["events"] });
      }
      return job;
    },
    refetchInterval: (query) => {
      const phase = query.state.data?.phase;
      return phase === "done" || phase === "failed" ? false : TRANSFER_REFRESH_MS;
    },
  });
}
