import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson } from "@/api/client";
import { type components } from "@/api/schema";

import { type ServerItem } from "./overview";

export type Evening = components["schemas"]["EveningResponse"];
export type EveningGame = components["schemas"]["EveningGameResponse"];
const EVENING_REFRESH_MS = 2_000;

function eveningKey(serverId: string) {
  return ["minigames-evening", serverId];
}

/** Games, players and scores, read from the console (refreshed while the server runs). */
export function useEvening(server: ServerItem) {
  return useQuery({
    queryKey: [...eveningKey(server.id), server.status],
    queryFn: ({ signal }) => getJson<Evening>(`/api/v1/servers/${server.id}/minigames`, signal),
    refetchInterval: server.running ? EVENING_REFRESH_MS : false,
    placeholderData: (previous) => previous,
  });
}

function useEveningAction<T = void>(
  serverId: string,
  path: "send" | "recall" | "announce" | "evenings" | "titles",
  body: (value: T) => unknown = () => undefined,
  method: "POST" | "PUT" = "POST",
) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (value: T) =>
      sendJson<unknown>(method, `/api/v1/servers/${serverId}/minigames/${path}`, body(value)),
    onSettled: () => queryClient.invalidateQueries({ queryKey: eveningKey(serverId) }),
  });
}

export function useSendToGame(serverId: string) {
  return useEveningAction<string>(serverId, "send", (game) => ({ game }));
}

export function useRecallPlayers(serverId: string) {
  return useEveningAction(serverId, "recall");
}

export function useAnnounceRanking(serverId: string) {
  return useEveningAction(serverId, "announce");
}

export function useNewEvening(serverId: string) {
  return useEveningAction(serverId, "evenings");
}

export type MinigamesUpdates = components["schemas"]["UpdatesResponse"];
export type MinigamesUpdate = components["schemas"]["UpdateResponse"];
export type UpdateStep = components["schemas"]["UpdateStep"];
export type FilesCheck = components["schemas"]["FilesCheckResponse"];

const UPDATE_REFRESH_MS = 700;
const JOURNAL_REFRESH_MS = 30_000;

/** The versions of the minigames, their journal, and the step of the update in progress. */
export function useMinigamesUpdates(serverId: string, { following = false }: { following?: boolean } = {}) {
  return useQuery({
    queryKey: ["minigames-updates", serverId],
    queryFn: ({ signal }) => getJson<MinigamesUpdates>(`/api/v1/servers/${serverId}/minigames/updates`, signal),
    refetchInterval: (query) => (following || query.state.data?.step ? UPDATE_REFRESH_MS : JOURNAL_REFRESH_MS),
  });
}

/** Everything that shows a version, or what is wrong with it. */
function useFilesAction<T, R>(serverId: string, path: "update" | "go-back" | "check", body: (value: T) => unknown) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (value: T) => sendJson<R>("POST", `/api/v1/servers/${serverId}/minigames/${path}`, body(value)),
    onSettled: () =>
      Promise.all(
        [eveningKey(serverId), ["minigames-updates", serverId], ["server-vitals", serverId], ["server-backups", serverId]].map(
          (queryKey) => queryClient.invalidateQueries({ queryKey }),
        ),
      ),
  });
}

export function useUpdateMinigames(serverId: string) {
  return useFilesAction<{ backup: boolean }, Evening>(serverId, "update", (options) => options);
}

/** ``revision``: the one that was shown, so that nothing else is put back. */
export function useGoBackMinigames(serverId: string) {
  return useFilesAction<number, Evening>(serverId, "go-back", (revision) => ({ revision }));
}

export function useCheckMinigames(serverId: string) {
  return useFilesAction<undefined, FilesCheck>(serverId, "check", () => undefined);
}

export function useSaveTitles(serverId: string) {
  return useEveningAction<components["schemas"]["TitlesRequest"]>(serverId, "titles", (titles) => titles, "PUT");
}
