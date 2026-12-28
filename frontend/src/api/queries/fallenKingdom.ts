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
      if (current?.tour?.state === "visiting" || current?.launching) return 1000;
      return server.running ? FK_REFRESH_MS : false;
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

/** The chunks a launch loads around the bases; asked again while some are missing. */
export function useFkPreloadPlan(serverId: string) {
  return useQuery({
    queryKey: [...fkKey(serverId), "preload"],
    queryFn: ({ signal }) =>
      getJson<components["schemas"]["FkPreloadPlanView"]>(`/api/v1/servers/${serverId}/fk/preload`, signal),
    refetchInterval: (query) => (query.state.data?.missing ? 5_000 : false),
  });
}

export function useFkGenerateBases(serverId: string) {
  return useFkMutation(serverId, () => sendJson<FkView>("POST", fkPath(serverId, "/preload")));
}

export function useFkSkipPreload(serverId: string) {
  return useFkMutation(serverId, () => sendJson<FkView>("POST", fkPath(serverId, "/preload/skip")));
}

export function useFkReplay(serverId: string) {
  const client = useQueryClient();
  return useFkMutation(serverId, async (confirm: string) => {
    const view = await sendJson<FkView>("POST", fkPath(serverId, "/replay"), { confirm });
    await client.invalidateQueries({ queryKey: ["server-backups", serverId] });
    return view;
  });
}

export type FkReports = components["schemas"]["FkReportsView"];
export type FkReport = components["schemas"]["FkReportView"];
export type FkScores = components["schemas"]["FkScoresView"];
export type FkTeamScore = components["schemas"]["FkTeamScoreView"];

/** The scores of the running game and of the finished ones (ADR 0068). */
export function useFkReports(server: ServerItem, enabled = true) {
  return useQuery({
    queryKey: [...fkKey(server.id), "reports", server.status],
    queryFn: ({ signal }) => getJson<FkReports>(fkPath(server.id, "/reports"), signal),
    enabled,
    refetchInterval: server.running ? 5_000 : false,
  });
}

/** A server stopped during its game: the scores the plugin saved then. */
export function useFkKeepReport(serverId: string) {
  return useFkMutation(serverId, () => sendJson<FkReports>("POST", fkPath(serverId, "/reports")));
}

export function useFkWinner(serverId: string, reportId: number) {
  return useFkMutation(serverId, (winner: string | null) =>
    sendJson<FkReports>("PUT", fkPath(serverId, `/reports/${String(reportId)}/winner`), { winner }),
  );
}

export function useFkAnnounceReport(serverId: string, reportId: number) {
  return useMutation({
    mutationFn: () => sendJson("POST", fkPath(serverId, `/reports/${String(reportId)}/announce`)),
  });
}

export function useFkDeleteReport(serverId: string, reportId: number) {
  return useFkMutation(serverId, () => sendJson("DELETE", fkPath(serverId, `/reports/${String(reportId)}`)));
}

export type FkTool = components["schemas"]["FkToolRequest"]["tool"];

export function useFkTool(serverId: string) {
  return useFkMutation(serverId, (body: { tool: FkTool; value: string; line: number; color: string }) =>
    sendJson("POST", fkPath(serverId, "/tools"), body),
  );
}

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

export function useFkGuard(serverId: string) {
  return useFkMutation(serverId, (enabled: boolean) => sendJson<FkView>("PUT", fkPath(serverId, "/guard"), { enabled }));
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

export type FkChest = components["schemas"]["LockedChest"];
export type FkChestContent = components["schemas"]["ChestContent"];
export type FkChestSlot = components["schemas"]["ChestSlot"];
export type FkItem = components["schemas"]["ItemInfo"];
export type FkOnlinePlayer = components["schemas"]["FkOnlinePlayer"];

/** Mount only in the game master's panel. Never reuse positions from another run. */
export function useFkRoster(server: ServerItem, locate: boolean, enabled: boolean) {
  return useQuery({
    queryKey: ["fk-roster", server.id, server.process?.started_at, locate],
    queryFn: () => sendJson<components["schemas"]["FkRoster"]>(
      "POST", fkPath(server.id, locate ? "/roster?locate=true" : "/roster"),
    ),
    enabled,
    gcTime: 0,
    staleTime: 9_000,
    refetchInterval: FK_REFRESH_MS,
    refetchOnWindowFocus: "always",
    retry: false,
  });
}

export function useFkJoin(serverId: string) {
  return useMutation({
    mutationFn: (target: string) => sendJson("POST", fkPath(serverId, "/join"), { target }),
  });
}

/** Lock chests read from the plugin's save, which it rewrites while it runs. */
export function useFkChests(server: ServerItem) {
  return useQuery({
    queryKey: ["fk-chests", server.id],
    queryFn: ({ signal }) => getJson<FkChest[]>(fkPath(server.id, "/chests"), signal),
    refetchInterval: server.running ? 5_000 : false,
  });
}

/** Items of the Minecraft client installed on this PC; empty without it. */
export function useFkItems(version: string) {
  return useQuery({
    queryKey: ["fk-items", version],
    queryFn: ({ signal }) => getJson<FkItem[]>(`/api/v1/fk/items?${new URLSearchParams({ version }).toString()}`, signal),
    staleTime: Infinity,
    retry: false,
  });
}

export function fkItemIcon(version: string, item: string) {
  return `/api/v1/fk/items/${encodeURIComponent(version)}/${item}.png`;
}

export function useFkChestOpen(serverId: string, key: string) {
  return useMutation({ mutationFn: () => sendJson<FkChestContent>("POST", fkPath(serverId, `/chests/${key}/open`)) });
}

export function useFkChestSave(serverId: string, key: string) {
  return useMutation({ mutationFn: (content: FkChestContent) => sendJson<FkChestContent>("PUT", fkPath(serverId, `/chests/${key}`), content) });
}

/** On request only: the running server writes its world before « Relire la carte ». */
export function useFkSaveWorld(serverId: string) {
  return useMutation({ mutationFn: () => sendJson("POST", fkPath(serverId, "/world/save")) });
}

/** Places prepared for lock chests; only the shipped map has some. */
export function useFkSpots(serverId: string, world: string, enabled: boolean) {
  return useQuery({
    queryKey: ["fk-spots", serverId, world],
    queryFn: ({ signal }) => getJson<components["schemas"]["FkSpotView"][]>(fkPath(serverId, "/spots"), signal),
    enabled,
    staleTime: Infinity,
  });
}

export function useFkSpotTp(serverId: string) {
  return useMutation({ mutationFn: (index: number) => sendJson("POST", fkPath(serverId, `/spots/${String(index)}/tp`)) });
}

export function useFkChestTp(serverId: string, key: string) {
  return useMutation({ mutationFn: () => sendJson("POST", fkPath(serverId, `/chests/${key}/tp`)) });
}
