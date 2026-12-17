import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson } from "@/api/client";
import { type components } from "@/api/schema";

export type ServerPlugins = components["schemas"]["ServerPluginsResponse"];
export type PluginItem = components["schemas"]["PluginResponse"];
export type PluginSource = components["schemas"]["PluginSource"];
export type PluginSearch = components["schemas"]["PluginSearchResponse"];
export type CatalogProject = components["schemas"]["CatalogProjectResponse"];
export type CatalogEntry = components["schemas"]["CatalogEntryResponse"];
export type PluginCategory = components["schemas"]["PluginCategory"];
export type PluginSort = components["schemas"]["PluginSort"];
export type PluginVersions = components["schemas"]["PluginVersionsResponse"];
export type PluginVersion = components["schemas"]["CatalogVersionResponse"];
export type PluginInstalled = components["schemas"]["PluginInstallResponse"];
export type PluginUpdates = components["schemas"]["PluginUpdatesResponse"];
export type PluginUpdate = components["schemas"]["PluginUpdateResponse"];
export type PlayersSide = components["schemas"]["PlayersSide"];
export type ModPlayers = components["schemas"]["ModPlayersResponse"];

/** A Paper server's plugins, or a Fabric server's mods: the same API under another path (ADR 0024). */
export type AddonKind = "plugins" | "mods" | "datapacks";

function pluginsUrl(
  serverId: string,
  suffix = "",
  params: Record<string, string> = {},
  kind: AddonKind = "plugins",
): `/api/${string}` {
  const query = new URLSearchParams(params).toString();
  return `/api/v1/servers/${serverId}/${kind}${suffix}${query ? `?${query}` : ""}`;
}

function serverPluginsKey(serverId: string, kind: AddonKind) {
  return [`server-${kind}`, serverId];
}

export function useServerPlugins(serverId: string, kind: AddonKind = "plugins") {
  return useQuery({
    queryKey: serverPluginsKey(serverId, kind),
    queryFn: ({ signal }) => getJson<ServerPlugins>(pluginsUrl(serverId, "", {}, kind), signal),
  });
}

export interface PluginSearchParams {
  query: string;
  source: PluginSource | null; // null: both
  offset: number;
  category: PluginCategory | null; // null: all
  sort: PluginSort | null; // null: relevance with a query, downloads without
}

/** A catalogue search, made only when asked (the sources limit their request rate). */
export function usePluginSearch(serverId: string, search: PluginSearchParams | null, kind: AddonKind = "plugins") {
  return useQuery({
    queryKey: [`${kind}-search`, serverId, search],
    queryFn: ({ signal }) => {
      const params: Record<string, string> = { query: search?.query ?? "", offset: String(search?.offset ?? 0) };
      if (search?.source) params.source = search.source;
      if (search?.category) params.category = search.category;
      if (search?.sort) params.sort = search.sort;
      return getJson<PluginSearch>(pluginsUrl(serverId, "/catalog", params, kind), signal);
    },
    enabled: search !== null,
    staleTime: 5 * 60_000,
    refetchOnWindowFocus: false,
  });
}

export function usePluginVersions(
  serverId: string,
  project: { source: PluginSource; project_id: string } | null,
  kind: AddonKind = "plugins",
) {
  const id = encodeURIComponent(project?.project_id ?? "");
  // Mods and datapacks come from Modrinth only: their path names no source.
  const path = kind !== "plugins" ? `/catalog/${id}/versions` : `/catalog/${project?.source ?? "modrinth"}/${id}/versions`;
  return useQuery({
    queryKey: [`${kind}-versions`, serverId, project?.source, project?.project_id],
    queryFn: ({ signal }) => getJson<PluginVersions>(pluginsUrl(serverId, path, {}, kind), signal),
    enabled: project !== null,
    staleTime: 5 * 60_000,
    refetchOnWindowFocus: false,
  });
}

function updatesKey(serverId: string, kind: AddonKind) {
  return [`${kind}-updates`, serverId];
}

/** Update check, on demand only: nothing is ever updated without the user. */
export function usePluginUpdates(serverId: string, enabled: boolean, kind: AddonKind = "plugins") {
  return useQuery({
    queryKey: updatesKey(serverId, kind),
    queryFn: ({ signal }) => getJson<PluginUpdates>(pluginsUrl(serverId, "/updates", {}, kind), signal),
    enabled,
    staleTime: Infinity,
    refetchOnWindowFocus: false,
  });
}

function modPlayersKey(serverId: string) {
  return ["mods-players", serverId];
}

/** What players need of each installed mod (Modrinth asked once, kept a while). */
export function useModPlayers(serverId: string, enabled: boolean) {
  return useQuery({
    queryKey: modPlayersKey(serverId),
    queryFn: ({ signal }) => getJson<ModPlayers>(pluginsUrl(serverId, "/players", {}, "mods"), signal),
    enabled,
    staleTime: 10 * 60_000,
    refetchOnWindowFocus: false,
  });
}

/** Changes answer with the new list: shown at once, events and updates refreshed. */
function usePluginsChanged(serverId: string, kind: AddonKind) {
  const queryClient = useQueryClient();
  return (list: ServerPlugins) => {
    queryClient.setQueryData(serverPluginsKey(serverId, kind), list);
    void queryClient.invalidateQueries({ queryKey: updatesKey(serverId, kind) });
    void queryClient.invalidateQueries({ queryKey: modPlayersKey(serverId) });
    void queryClient.invalidateQueries({ queryKey: ["events"] });
  };
}

export function useSetPluginEnabled(serverId: string, kind: AddonKind = "plugins") {
  const changed = usePluginsChanged(serverId, kind);
  return useMutation({
    mutationFn: (request: { file_name: string; enabled: boolean }) =>
      sendJson<ServerPlugins>("PUT", pluginsUrl(serverId, "/state", {}, kind), request),
    onSuccess: changed,
  });
}

/** Destructive: confirmed by the jar's name. Its settings folder stays. */
export function useDeletePlugin(serverId: string, kind: AddonKind = "plugins") {
  const changed = usePluginsChanged(serverId, kind);
  return useMutation({
    mutationFn: (fileName: string) =>
      sendJson<ServerPlugins>("DELETE", pluginsUrl(serverId, "", { file: fileName, confirm: fileName }, kind)),
    onSuccess: changed,
  });
}

export function useInstallPlugin(serverId: string, kind: AddonKind = "plugins") {
  const changed = usePluginsChanged(serverId, kind);
  return useMutation({
    mutationFn: (request: { source: PluginSource; project_id: string; version_id: string }) =>
      sendJson<PluginInstalled>("POST", pluginsUrl(serverId, "/install", {}, kind), request),
    onSuccess: changed,
  });
}

export function useUpdatePlugin(serverId: string, kind: AddonKind = "plugins") {
  const changed = usePluginsChanged(serverId, kind);
  return useMutation({
    mutationFn: (request: { file_name: string; version_id: string }) =>
      sendJson<PluginInstalled>("POST", pluginsUrl(serverId, "/update", {}, kind), request),
    onSuccess: changed,
  });
}

export type ServerDatapacks = components["schemas"]["ServerDatapacksResponse"];
export type DatapackItem = components["schemas"]["DatapackResponse"];
export type DatapackInstalled = components["schemas"]["DatapackInstallResponse"];

const DATAPACKS_PENDING_REFRESH_MS = 10_000; // a restart elsewhere clears what waits

function serverDatapacksKey(serverId: string) {
  return ["server-datapacks", serverId];
}

/** A world's datapacks, and the changes waiting for a reload (ADR 0034). */
export function useServerDatapacks(serverId: string) {
  return useQuery({
    queryKey: serverDatapacksKey(serverId),
    queryFn: ({ signal }) => getJson<ServerDatapacks>(pluginsUrl(serverId, "", {}, "datapacks"), signal),
    refetchInterval: (query) => (query.state.data?.pending ? DATAPACKS_PENDING_REFRESH_MS : false),
  });
}

function useDatapacksChanged(serverId: string) {
  const queryClient = useQueryClient();
  return (list: ServerDatapacks) => {
    queryClient.setQueryData(serverDatapacksKey(serverId), list);
    void queryClient.invalidateQueries({ queryKey: updatesKey(serverId, "datapacks") });
    void queryClient.invalidateQueries({ queryKey: ["events"] });
  };
}

export function useSetDatapackEnabled(serverId: string) {
  const changed = useDatapacksChanged(serverId);
  return useMutation({
    mutationFn: (request: { file_name: string; enabled: boolean }) =>
      sendJson<ServerDatapacks>("PUT", pluginsUrl(serverId, "/state", {}, "datapacks"), request),
    onSuccess: changed,
  });
}

/** Destructive: confirmed by the pack's name. */
export function useDeleteDatapack(serverId: string) {
  const changed = useDatapacksChanged(serverId);
  return useMutation({
    mutationFn: (fileName: string) =>
      sendJson<ServerDatapacks>(
        "DELETE",
        pluginsUrl(serverId, "", { file: fileName, confirm: fileName }, "datapacks"),
      ),
    onSuccess: changed,
  });
}

export function useInstallDatapack(serverId: string) {
  const changed = useDatapacksChanged(serverId);
  return useMutation({
    mutationFn: (request: { source: PluginSource; project_id: string; version_id: string }) =>
      sendJson<DatapackInstalled>("POST", pluginsUrl(serverId, "/install", {}, "datapacks"), request),
    onSuccess: changed,
  });
}

export function useUpdateDatapack(serverId: string) {
  const changed = useDatapacksChanged(serverId);
  return useMutation({
    mutationFn: (request: { file_name: string; version_id: string }) =>
      sendJson<DatapackInstalled>("POST", pluginsUrl(serverId, "/update", {}, "datapacks"), request),
    onSuccess: changed,
  });
}

/** "Appliquer maintenant": the server reloads its datapacks. */
export function useApplyDatapacks(serverId: string) {
  const changed = useDatapacksChanged(serverId);
  return useMutation({
    mutationFn: () => sendJson<ServerDatapacks>("POST", pluginsUrl(serverId, "/reload", {}, "datapacks")),
    onSuccess: changed,
  });
}
