import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, putBlob, sendJson } from "@/api/client";
import { type components } from "@/api/schema";

import { type ServerList, type ServerItem } from "./overview";
import { INSTALL_REFRESH_MS, isFinished } from "./java";

export type Minigames = components["schemas"]["MinigamesResponse"];
export type ServerCreate = components["schemas"]["ServerCreateRequest"];
export type ServerInstall = components["schemas"]["ServerInstallResponse"];

export const serverInstallKey = (serverId: string) => ["server-install", serverId] as const;

/** Servers changed: refresh the lists and the events that show them. */
export function useServersChanged() {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: ["servers"] });
    void queryClient.invalidateQueries({ queryKey: ["events"] });
  };
}

/** Creates a server; the backend then installs its files in the background. */
/** The games of a minigames server: part of the application, they never change while it runs. */
export function useMinigames(enabled: boolean) {
  return useQuery({
    queryKey: ["minigames"],
    queryFn: ({ signal }) => getJson<Minigames>("/api/v1/minigames", signal),
    staleTime: Infinity,
    enabled,
  });
}

export function useCreateServer() {
  const changed = useServersChanged();
  return useMutation({
    mutationFn: (request: ServerCreate) => sendJson<ServerItem>("POST", "/api/v1/servers", request),
    onSuccess: changed,
  });
}

/** The server's icon, reloaded when it changes (ADR 0040); null without one. */
export function serverIconUrl(server: Pick<ServerItem, "id" | "icon_version">): string | null {
  // `== null`: a payload without the field (an older backend, a test mock) has no icon either.
  return server.icon_version == null ? null : `/api/v1/servers/${server.id}/icon?v=${String(server.icon_version)}`;
}

/** Sets the server's icon from a picture; MineControl makes it 64 x 64. */
export function useUploadIcon(serverId: string) {
  const changed = useServersChanged();
  return useMutation({
    mutationFn: (picture: Blob) => putBlob<ServerItem>(`/api/v1/servers/${serverId}/icon`, picture),
    onSuccess: changed,
  });
}

export function useDeleteIcon(serverId: string) {
  const changed = useServersChanged();
  return useMutation({
    mutationFn: () => sendJson("DELETE", `/api/v1/servers/${serverId}/icon`),
    onSuccess: changed,
  });
}

export type ServerUpdate = components["schemas"]["ServerUpdateRequest"];

/** Changes a stopped server's configuration; fields left out stay as they are. */
export function useUpdateServer(serverId: string) {
  const changed = useServersChanged();
  return useMutation({
    mutationFn: (request: ServerUpdate) => sendJson<ServerItem>("PATCH", `/api/v1/servers/${serverId}`, request),
    onSuccess: changed,
  });
}

/** Running or not: a running server gets the new difficulty in game at once. */
export function useSetDifficulty(serverId: string) {
  const changed = useServersChanged();
  return useMutation({
    mutationFn: (difficulty: components["schemas"]["Difficulty"]) =>
      sendJson<ServerItem>("PUT", `/api/v1/servers/${serverId}/difficulty`, { difficulty }),
    onSuccess: changed,
  });
}

export type Reliability = components["schemas"]["ReliabilityResponse"];

/** Crash restarts, daily restart and start with MineControl: applied at once, running or not. */
export function useSetReliability(serverId: string) {
  const changed = useServersChanged();
  return useMutation({
    mutationFn: (request: Reliability) =>
      sendJson<ServerItem>("PUT", `/api/v1/servers/${serverId}/reliability`, request),
    onSuccess: changed,
  });
}

/** Polls the installation of a server's files until it ends. */
export function useServerInstall(serverId: string) {
  const changed = useServersChanged();
  return useQuery({
    queryKey: serverInstallKey(serverId),
    queryFn: async ({ signal }) => {
      const job = await getJson<ServerInstall>(`/api/v1/servers/${serverId}/install`, signal);
      if (isFinished(job)) changed();
      return job;
    },
    refetchInterval: (query) =>
      query.state.data && isFinished(query.state.data) ? false : INSTALL_REFRESH_MS,
  });
}

/** Installs a server's files again, after a failure. */
export function useReinstallServer() {
  const queryClient = useQueryClient();
  const changed = useServersChanged();
  return useMutation({
    mutationFn: (serverId: string) =>
      sendJson<ServerInstall>("POST", `/api/v1/servers/${serverId}/install`),
    onSuccess: (job) => {
      queryClient.setQueryData(serverInstallKey(job.server_id), job);
      changed();
    },
  });
}

/** Ends the world's preparation at the end of an installation (ADR 0039). */
export function useSkipWorld() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (serverId: string) => sendJson("POST", `/api/v1/servers/${serverId}/install/skip-world`),
    onSuccess: (_, serverId) => {
      void queryClient.invalidateQueries({ queryKey: serverInstallKey(serverId) });
    },
  });
}

export type Pregen = components["schemas"]["PregenResponse"];
export const PREGEN_REFRESH_MS = 5_000;

function pregenKey(serverId: string) {
  return ["pregen", serverId];
}

/** The world's pre-generation; followed while the server runs, asked again when its status changes. */
export function usePregen(server: ServerItem) {
  return useQuery({
    queryKey: [...pregenKey(server.id), server.status],
    queryFn: ({ signal }) => getJson<Pregen>(`/api/v1/servers/${server.id}/pregen`, signal),
    refetchInterval: (query) =>
      server.running && query.state.data?.installed && query.state.data.state !== "done" ? PREGEN_REFRESH_MS : false,
  });
}

function usePregenMutation<T>(serverId: string, send: (value: T) => Promise<Pregen>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: send,
    onSuccess: (pregen) => {
      queryClient.setQueriesData({ queryKey: pregenKey(serverId) }, pregen);
      void queryClient.invalidateQueries({ queryKey: pregenKey(serverId) });
      void queryClient.invalidateQueries({ queryKey: ["server-worlds", serverId] });
    },
  });
}

/** Sets the zone to pre-generate; installs Chunky first if needed (server stopped). */
export function useSetPregen(serverId: string) {
  return usePregenMutation(serverId, (radius: number) =>
    sendJson<Pregen>("PUT", `/api/v1/servers/${serverId}/pregen`, { radius_blocks: radius }),
  );
}

export function usePausePregen(serverId: string) {
  return usePregenMutation(serverId, () => sendJson<Pregen>("POST", `/api/v1/servers/${serverId}/pregen/pause`));
}

export function useResumePregen(serverId: string) {
  return usePregenMutation(serverId, () => sendJson<Pregen>("POST", `/api/v1/servers/${serverId}/pregen/resume`));
}

export type ServerAction = "start" | "stop" | "restart";

/** Replaces one server in the cached list, then refreshes it from the backend. */
export function useServerUpdated() {
  const queryClient = useQueryClient();
  const changed = useServersChanged();
  return (server: ServerItem) => {
    queryClient.setQueryData<ServerList>(["servers"], (list) =>
      list ? { ...list, items: list.items.map((item) => (item.id === server.id ? server : item)) } : list,
    );
    changed();
  };
}

export function useServerAction() {
  const updated = useServerUpdated();
  return useMutation({
    mutationFn: ({ serverId, action }: { serverId: string; action: ServerAction }) =>
      sendJson<ServerItem>("POST", `/api/v1/servers/${serverId}/${action}`),
    onSuccess: updated,
  });
}

/** Kills the server's process: confirmed by repeating its name. */
export function useForceStopServer() {
  const updated = useServerUpdated();
  return useMutation({
    mutationFn: ({ serverId, confirm }: { serverId: string; confirm: string }) =>
      sendJson<ServerItem>(
        "POST",
        `/api/v1/servers/${serverId}/force-stop?confirm=${encodeURIComponent(confirm)}`,
      ),
    onSuccess: updated,
  });
}

/** Records the user's explicit acceptance of the Minecraft EULA. */
export function useAcceptEula() {
  const updated = useServerUpdated();
  return useMutation({
    mutationFn: (serverId: string) =>
      sendJson<ServerItem>("POST", `/api/v1/servers/${serverId}/eula`, { accept: true }),
    onSuccess: updated,
  });
}

/** Deletes a stopped server and its folder: confirmed by repeating its name. */
export function useDeleteServer() {
  const changed = useServersChanged();
  return useMutation({
    mutationFn: ({ serverId, confirm }: { serverId: string; confirm: string }) =>
      sendJson("DELETE", `/api/v1/servers/${serverId}?confirm=${encodeURIComponent(confirm)}`),
    onSuccess: changed,
  });
}
