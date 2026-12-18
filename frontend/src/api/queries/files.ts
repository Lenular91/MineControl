import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson, uploadFile } from "@/api/client";
import { type components } from "@/api/schema";

export type ServerDirectory = components["schemas"]["DirectoryResponse"];
export type FileEntry = components["schemas"]["FileEntryResponse"];
export type FileContent = components["schemas"]["FileContentResponse"];

function serverFilesKey(serverId: string, path?: string) {
  return path === undefined ? ["server-files", serverId] : ["server-files", serverId, path];
}

function filesUrl(serverId: string, suffix = "", params: Record<string, string> = {}): `/api/${string}` {
  const query = new URLSearchParams(params).toString();
  return `/api/v1/servers/${serverId}/files${suffix}${query ? `?${query}` : ""}`;
}

/** The entries of one folder of the server ("" for the server folder). */
export function useServerFiles(serverId: string, path: string) {
  return useQuery({
    queryKey: serverFilesKey(serverId, path),
    queryFn: ({ signal }) => getJson<ServerDirectory>(filesUrl(serverId, "", { path }), signal),
  });
}

/** A text file, read fresh each time it is opened. */
export function useFileContent(serverId: string, path: string | null) {
  return useQuery({
    queryKey: ["server-file", serverId, path],
    queryFn: ({ signal }) => getJson<FileContent>(filesUrl(serverId, "/content", { path: path ?? "" }), signal),
    enabled: path !== null,
    gcTime: 0,
    staleTime: Infinity, // never replaced under the user's edits; reloaded on demand
    refetchOnWindowFocus: false,
  });
}

export function fileDownloadUrl(serverId: string, path: string): string {
  return filesUrl(serverId, "/download", { path });
}

/** Changes answer with the folder they touched: shown at once, the rest refreshed. */
function useFolderChanged(serverId: string) {
  const queryClient = useQueryClient();
  return (directory: ServerDirectory) => {
    queryClient.setQueryData(serverFilesKey(serverId, directory.path), directory);
    void queryClient.invalidateQueries({ queryKey: serverFilesKey(serverId) });
    void queryClient.invalidateQueries({ queryKey: ["events"] });
  };
}

export function useWriteFile(serverId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (request: { path: string; content: string; base_version: string | null }) =>
      sendJson<FileContent>("PUT", filesUrl(serverId, "/content"), request),
    onSuccess: (file) => {
      queryClient.setQueryData(["server-file", serverId, file.path], file);
      void queryClient.invalidateQueries({ queryKey: serverFilesKey(serverId) });
      void queryClient.invalidateQueries({ queryKey: ["events"] });
    },
  });
}

export function useCreateFolder(serverId: string) {
  const changed = useFolderChanged(serverId);
  return useMutation({
    mutationFn: (path: string) => sendJson<ServerDirectory>("POST", filesUrl(serverId, "/folders"), { path }),
    onSuccess: changed,
  });
}

export function useRenameEntry(serverId: string) {
  const changed = useFolderChanged(serverId);
  return useMutation({
    mutationFn: (request: { path: string; new_name: string }) =>
      sendJson<ServerDirectory>("POST", filesUrl(serverId, "/rename"), request),
    onSuccess: changed,
  });
}

/** Destructive: confirmed by the entry's name. */
export function useDeleteEntry(serverId: string) {
  const changed = useFolderChanged(serverId);
  return useMutation({
    mutationFn: (entry: { path: string; name: string }) =>
      sendJson<ServerDirectory>("DELETE", filesUrl(serverId, "", { path: entry.path, confirm: entry.name })),
    onSuccess: changed,
  });
}

export interface UploadRequest {
  folder: string;
  file: File;
  overwrite: boolean;
  onProgress: (sent: number, total: number) => void;
}

export function useUploadFile(serverId: string) {
  const changed = useFolderChanged(serverId);
  return useMutation({
    mutationFn: ({ folder, file, overwrite, onProgress }: UploadRequest) =>
      uploadFile(
        filesUrl(serverId, "/upload", { folder, name: file.name, overwrite: String(overwrite) }),
        file,
        onProgress,
      ) as Promise<ServerDirectory>,
    onSuccess: changed,
  });
}
