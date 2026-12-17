import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, getJson, sendJson, uploadFile } from "@/api/client";
import { type components } from "@/api/schema";

import { type ServerItem } from "./overview";
import { type ServerInstall, serverInstallKey, useServersChanged } from "./servers";
import { type PluginSort } from "./addons";

export type ModpackSearch = components["schemas"]["ModpackSearchResponse"];
export type ModpackProject = components["schemas"]["ModpackProjectResponse"];
export type ModpackVersions = components["schemas"]["ModpackVersionListResponse"];
export type ModpackVersion = components["schemas"]["ModpackVersionResponse"];
export type ModpackPreview = components["schemas"]["ModpackPreviewResponse"];
export type ModpackServerCreate = components["schemas"]["ModpackServerCreateRequest"];
export type ModpackLoader = components["schemas"]["ModpackLoader"];

export interface ModpackSearchParams {
  query: string;
  offset: number;
  sort: PluginSort | null;
  loader: ModpackLoader | null;
}

export function useModpackSearch(params: ModpackSearchParams) {
  const query = new URLSearchParams({ query: params.query, offset: String(params.offset) });
  if (params.sort) query.set("sort", params.sort);
  if (params.loader) query.set("loader", params.loader);
  return useQuery({
    queryKey: ["modpack-search", params],
    queryFn: ({ signal }) => getJson<ModpackSearch>(`/api/v1/modpacks/catalog?${query.toString()}`, signal),
    staleTime: 5 * 60_000,
    refetchOnWindowFocus: false,
    placeholderData: (previous) => previous,
  });
}

/** A pack's versions; ``loader`` keeps only that loader's (a server's update). */
export function useModpackVersions(projectId: string | null, loader: ModpackLoader | null = null) {
  const query = loader ? `?loader=${loader}` : "";
  return useQuery({
    queryKey: ["modpack-versions", projectId, loader],
    queryFn: ({ signal }) =>
      getJson<ModpackVersions>(
        `/api/v1/modpacks/catalog/${encodeURIComponent(projectId ?? "")}/versions${query}`,
        signal,
      ),
    enabled: projectId !== null,
    staleTime: 5 * 60_000,
    refetchOnWindowFocus: false,
  });
}

/** Downloads a catalogue version (checked by the backend) and reads what it holds. */
export function useDownloadModpack() {
  return useMutation({
    mutationFn: ({ projectId, versionId }: { projectId: string; versionId: string }) =>
      sendJson<ModpackPreview>(
        "POST",
        `/api/v1/modpacks/catalog/${encodeURIComponent(projectId)}/versions/${encodeURIComponent(versionId)}/download`,
      ),
  });
}

export interface ModpackUploadRequest {
  file: File;
  onProgress: (sent: number, total: number) => void;
}

/** Sends a .mrpack chosen by the user; the backend reads and checks it. */
export function useUploadModpack() {
  return useMutation({
    mutationFn: ({ file, onProgress }: ModpackUploadRequest) =>
      uploadFile(
        `/api/v1/modpacks/uploads?${new URLSearchParams({ name: file.name }).toString()}`,
        file,
        onProgress,
      ) as Promise<ModpackPreview>,
  });
}

/** Forgets a received pack the user did not keep (best effort). */
export function discardModpack(uploadId: string): void {
  void sendJson("DELETE", `/api/v1/modpacks/uploads/${encodeURIComponent(uploadId)}`).catch(() => undefined);
}

export type ServerModpack = components["schemas"]["ServerModpackResponse"];
export type ModpackUpdatePlan = components["schemas"]["ModpackUpdatePlanResponse"];

const serverModpackKey = (serverId: string) => ["server-modpack", serverId] as const;

/** The pack a server was made from; null when it was not made from one. */
export function useServerModpack(serverId: string) {
  return useQuery({
    queryKey: serverModpackKey(serverId),
    queryFn: async ({ signal }) => {
      try {
        return await getJson<ServerModpack>(`/api/v1/servers/${serverId}/modpack`, signal);
      } catch (error) {
        if (error instanceof ApiError && error.code === "server_has_no_modpack") return null;
        throw error;
      }
    },
  });
}

/** What updating the server's pack to a received one would change; nothing is changed. */
export function usePlanModpackUpdate(serverId: string) {
  return useMutation({
    mutationFn: (uploadId: string) =>
      sendJson<ModpackUpdatePlan>("POST", `/api/v1/servers/${serverId}/modpack/plan`, { upload_id: uploadId }),
  });
}

/** Starts the update (a backup first); it is followed as an installation. */
export function useUpdateServerModpack(serverId: string) {
  const queryClient = useQueryClient();
  const changed = useServersChanged();
  return useMutation({
    mutationFn: (uploadId: string) =>
      sendJson<ServerInstall>("POST", `/api/v1/servers/${serverId}/modpack/update`, { upload_id: uploadId }),
    onSuccess: (job) => {
      queryClient.setQueryData(serverInstallKey(job.server_id), job);
      changed();
    },
  });
}

export function useCreateModpackServer() {
  const changed = useServersChanged();
  return useMutation({
    mutationFn: (request: ModpackServerCreate) => sendJson<ServerItem>("POST", "/api/v1/servers/modpack", request),
    onSuccess: changed,
  });
}
