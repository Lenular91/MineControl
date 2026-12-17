import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson } from "@/api/client";
import { type components } from "@/api/schema";

import { type ServerItem } from "./overview";
import { METRICS_REFRESH_MS } from "./monitoring";

export type ServerPlayers = components["schemas"]["ServerPlayersResponse"];
export type PlayerActionRequest = components["schemas"]["PlayerActionRequest"];
export type PlayerActionResult = components["schemas"]["PlayerActionResult"];
export type PlayerActionName = PlayerActionRequest["action"];

function serverPlayersKey(serverId: string) {
  return ["server-players", serverId];
}

/** Who is online, and the whitelist, operators and bans Minecraft keeps. */
export function useServerPlayers(serverId: string) {
  return useQuery({
    queryKey: serverPlayersKey(serverId),
    queryFn: ({ signal }) => getJson<ServerPlayers>(`/api/v1/servers/${serverId}/players`, signal),
    refetchInterval: METRICS_REFRESH_MS, // players are counted at the pace of the metrics
  });
}

/** Sends a player action; the answer carries the lists as Minecraft saved them. */
export function usePlayerAction(serverId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (request: PlayerActionRequest) =>
      sendJson<PlayerActionResult>("POST", `/api/v1/servers/${serverId}/players/actions`, request),
    onSuccess: (result) => {
      queryClient.setQueryData(serverPlayersKey(serverId), result.players);
      void queryClient.invalidateQueries({ queryKey: ["events"] });
    },
  });
}

export type ServerStats = components["schemas"]["ServerStatsResponse"];
export type PlayerStats = components["schemas"]["PlayerStatsResponse"];
export type StatsPeriod = components["schemas"]["Period"];
export type StatUnit = components["schemas"]["Unit"];
export type RecordKind = components["schemas"]["RecordKind"];

export const STATS_REFRESH_MS = 60_000; // Minecraft writes them about every 5 minutes
export const STATS_NAMES_REFRESH_MS = 5_000; // until the French names are loaded

function statsRefresh(server: ServerItem, data: { names_ready: boolean } | undefined): number | false {
  if (data && !data.names_ready) return STATS_NAMES_REFRESH_MS;
  return server.running ? STATS_REFRESH_MS : false;
}

export function useServerStats(server: ServerItem, period: StatsPeriod) {
  return useQuery({
    queryKey: ["server-stats", server.id, period],
    queryFn: ({ signal }) =>
      getJson<ServerStats>(`/api/v1/servers/${server.id}/stats?period=${period}`, signal),
    refetchInterval: (query) => statsRefresh(server, query.state.data),
  });
}

export function usePlayerStats(server: ServerItem, uuid: string, period: StatsPeriod) {
  return useQuery({
    queryKey: ["server-stats", server.id, period, uuid],
    queryFn: ({ signal }) =>
      getJson<PlayerStats>(`/api/v1/servers/${server.id}/stats/players/${uuid}?period=${period}`, signal),
    refetchInterval: (query) => statsRefresh(server, query.state.data),
  });
}
