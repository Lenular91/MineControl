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
  path: "send" | "recall" | "announce" | "evenings" | "update" | "titles",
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

export function useUpdateMinigames(serverId: string) {
  return useEveningAction(serverId, "update");
}

export function useSaveTitles(serverId: string) {
  return useEveningAction<components["schemas"]["TitlesRequest"]>(serverId, "titles", (titles) => titles, "PUT");
}
