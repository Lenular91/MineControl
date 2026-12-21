import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson } from "@/api/client";
import { type components } from "@/api/schema";

import { type ServerItem } from "./overview";

export type FkView = components["schemas"]["FkView"];
/** Every field is in the answers (the request may leave out those with a default). */
export type FkTeam = Required<components["schemas"]["FkTeamBody"]>;
export type FkStep = components["schemas"]["FkStepView"];
export type FkGameAction = "start" | "pause" | "resume" | "stop";
const FK_REFRESH_MS = 3_000;

function fkKey(serverId: string) {
  return ["fallen-kingdom", serverId];
}

/** The game's set-up and its state read from the console (refreshed while the server runs). */
export function useFallenKingdom(server: ServerItem) {
  return useQuery({
    queryKey: [...fkKey(server.id), server.status],
    queryFn: ({ signal }) => getJson<FkView>(`/api/v1/servers/${server.id}/fk`, signal),
    refetchInterval: (query) => {
      const current = query.state.data;
      if (current?.tour?.state === "visiting") return 1000;
      if (current?.prize && ["scheduled", "locating", "locked", "checking"].includes(current.prize.phase)) return 1000;
      return server.running || current?.launching ? FK_REFRESH_MS : false;
    },
  });
}

function useFkMutation<T, R = FkView>(serverId: string, send: (value: T) => Promise<R>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: send,
    onSettled: async () => {
      await queryClient.invalidateQueries({ queryKey: fkKey(serverId) });
    },
  });
}

function fkPath(serverId: string, path: string) {
  return `/api/v1/servers/${serverId}/fk${path}` as const;
}

export function useFkTeams(serverId: string) {
  return useFkMutation(serverId, (body: { game_master: string | null; teams: FkTeam[]; expected_world: string }) =>
    sendJson<FkView>("PUT", fkPath(serverId, "/teams"), body),
  );
}

export function useFkSplit(serverId: string) {
  return useFkMutation(serverId, (sizes: number[]) =>
    sendJson<FkView>("POST", fkPath(serverId, "/teams/split"), { sizes }),
  );
}

export function useFkShuffle(serverId: string) {
  return useFkMutation(serverId, () => sendJson<FkView>("POST", fkPath(serverId, "/teams/shuffle")));
}

export function useFkPlayers(serverId: string) {
  return useFkMutation(serverId, (body: { expected_players: number; teams: number }) =>
    sendJson<FkView>("PUT", fkPath(serverId, "/players"), body),
  );
}

export function useFkRules(serverId: string) {
  return useFkMutation(serverId, (rules: Record<string, number | boolean>) =>
    sendJson<FkView>("PUT", fkPath(serverId, "/rules"), { rules }),
  );
}

export function useFkPreset(serverId: string) {
  return useFkMutation(serverId, (preset: "classique" | "rapide") =>
    sendJson<FkView>("POST", fkPath(serverId, "/rules/preset"), { preset }),
  );
}

export function useFkPrepare(serverId: string) {
  return useFkMutation(serverId, () => sendJson<FkStep[]>("POST", fkPath(serverId, "/prepare")));
}

export function useFkGoToBase(serverId: string) {
  return useFkMutation(serverId, (team: string) =>
    sendJson<{ command: string }>("POST", fkPath(serverId, `/bases/${encodeURIComponent(team)}/go`)),
  );
}

export function useFkGame(serverId: string) {
  return useFkMutation(serverId, (action: FkGameAction) =>
    sendJson<FkView>("POST", fkPath(serverId, `/game/${action}`)),
  );
}

export function useFkReplay(serverId: string) {
  const client = useQueryClient();
  return useFkMutation(serverId, async (confirm: string) => {
    const view = await sendJson<FkView>("POST", fkPath(serverId, "/replay"), { confirm });
    await client.invalidateQueries({ queryKey: ["server-backups", serverId] });
    return view;
  });
}

export type FkTool = components["schemas"]["FkToolRequest"]["tool"];

export function useFkTool(serverId: string) {
  return useFkMutation(serverId, (body: { tool: FkTool; value: string; line: number; color: string }) =>
    sendJson("POST", fkPath(serverId, "/tools"), body),
  );
}

export type FkPrize = components["schemas"]["Prize"];
export type FkMessage = components["schemas"]["Announcement"];

export function useFkArena(serverId: string) {
  return useFkMutation(serverId, (body: Pick<FkView, "world" | "arena">) =>
    sendJson<FkView>("PUT", fkPath(serverId, "/arena"), body),
  );
}

export function useFkChat(serverId: string) {
  return useFkMutation(serverId, (body: FkMessage) => sendJson("POST", fkPath(serverId, "/chat"), body));
}

export function useFkAutomatic(serverId: string) {
  return useFkMutation(serverId, (enabled: boolean) => sendJson("PUT", fkPath(serverId, "/automatic"), { enabled }));
}

export function useFkSpot(serverId: string) {
  return useMutation({ mutationFn: () => getJson<components["schemas"]["Spot"]>(fkPath(serverId, "/spot")) });
}

export function useFkPrize(serverId: string) {
  return useFkMutation(serverId, (body: FkPrize | null) =>
    body ? sendJson("POST", fkPath(serverId, "/prize"), body) : sendJson("DELETE", fkPath(serverId, "/prize")),
  );
}

export type FkSurvey = components["schemas"]["Survey"];
export type TerrainQuery = ReturnType<typeof useFkTerrain>;

/** A terrain snapshot is shared by the map and chest editors. Never poll region files. */
export function useFkTerrain(serverId: string, view: FkView, enabled: boolean) {
  return useQuery({
    queryKey: ["fk-terrain", serverId, view.world, view.teams.map(t => [t.name, t.color]), view.arena?.x ?? 0, view.arena?.z ?? 0],
    queryFn: ({ signal }) => getJson<FkSurvey>(fkPath(serverId, "/terrain"), signal),
    enabled,
    retry: false,
    staleTime: Infinity,
    refetchOnWindowFocus: false,
  });
}

export function useFkUseSites(serverId: string) {
  return useFkMutation(serverId, (token: string) =>
    sendJson<FkView>("POST", fkPath(serverId, "/terrain/apply"), { token }),
  );
}

export function useFkTour(serverId: string) {
  return useFkMutation(serverId, (world: string | null) =>
    world === null ? sendJson<unknown>("DELETE", fkPath(serverId, "/tour"))
      : sendJson<unknown>("POST", fkPath(serverId, "/tour"), { world }),
  );
}
