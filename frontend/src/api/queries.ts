import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, getJson, putBlob, sendJson, uploadFile } from "@/api/client";
import type { components } from "@/api/schema";
import { transitions } from "@/api/transitions";
import { notify } from "@/lib/notify";

export type Health = components["schemas"]["HealthResponse"];
export type SystemInfo = components["schemas"]["SystemResponse"];

export const HEALTH_REFRESH_MS = 10_000;
export const SYSTEM_REFRESH_MS = 3_000;

export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: ({ signal }) => getJson<Health>("/api/v1/health", signal),
    refetchInterval: HEALTH_REFRESH_MS,
  });
}

export function useSystem() {
  return useQuery({
    queryKey: ["system"],
    queryFn: ({ signal }) => getJson<SystemInfo>("/api/v1/system", signal),
    refetchInterval: SYSTEM_REFRESH_MS,
  });
}

export type ServerList = components["schemas"]["ServerListResponse"];
export type ServerItem = components["schemas"]["ServerResponse"];
export type EventItem = components["schemas"]["EventResponse"];
type EventList = components["schemas"]["EventListResponse"];

export const SERVERS_REFRESH_MS = 5_000;
export const EVENTS_REFRESH_MS = 10_000;

export const SERVERS_BUSY_REFRESH_MS = 1_000;

/** A server whose state changes by itself soon: starting, stopping or installing. */
export function isChanging(server: ServerItem): boolean {
  return (
    server.status === "starting" || server.status === "stopping" || server.install_state === "installing"
  );
}

export function useServers() {
  const queryClient = useQueryClient();
  return useQuery({
    queryKey: ["servers"],
    queryFn: async ({ signal }) => {
      const before = queryClient.getQueryData<ServerList>(["servers"]);
      const list = await getJson<ServerList>("/api/v1/servers", signal);
      // A start or a stop ends in the background: say so, wherever the user is.
      if (before) for (const change of transitions(before.items, list.items)) notify(change);
      return list;
    },
    // follow transitions closely, idle servers at a calm pace
    refetchInterval: (query) =>
      query.state.data?.items.some(isChanging) ? SERVERS_BUSY_REFRESH_MS : SERVERS_REFRESH_MS,
  });
}

export function useEvents(limit: number) {
  return useQuery({
    queryKey: ["events", limit],
    queryFn: ({ signal }) =>
      getJson<EventList>(`/api/v1/events?limit=${String(limit)}`, signal),
    refetchInterval: EVENTS_REFRESH_MS,
  });
}

export type Catalog = components["schemas"]["CatalogResponse"];
export type CatalogVersion = components["schemas"]["CatalogVersion"];
export type CatalogVersionDetail = components["schemas"]["CatalogVersionDetail"];

const CATALOG_KEY = ["catalog"] as const;
const CATALOG_STALE_MS = 5 * 60_000; // the backend caches it for an hour anyway

export function useCatalog() {
  return useQuery({
    queryKey: CATALOG_KEY,
    queryFn: ({ signal }) => getJson<Catalog>("/api/v1/catalog/versions", signal),
    staleTime: CATALOG_STALE_MS,
  });
}

/** Asks the backend to download the catalogue again (it falls back to its cache offline). */
export function useRefreshCatalog() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => getJson<Catalog>("/api/v1/catalog/versions?refresh=true"),
    onSuccess: (catalog) => {
      queryClient.setQueryData(CATALOG_KEY, catalog);
    },
  });
}

export type PerformanceAvailability = components["schemas"]["PerformanceAvailability"];

/** The performance mods an optimized server would get (ADR 0038); none asked for Paper. */
export function usePerformanceAvailability(
  software: components["schemas"]["ServerSoftware"],
  versionId: string,
  enabled = true,
) {
  return useQuery({
    queryKey: ["catalog", "performance", software, versionId],
    queryFn: ({ signal }) =>
      getJson<PerformanceAvailability>(
        `/api/v1/catalog/performance?${new URLSearchParams({ software, minecraft_version: versionId }).toString()}`,
        signal,
      ),
    enabled: enabled && software !== "paper" && versionId !== "",
    staleTime: CATALOG_STALE_MS,
  });
}

export function useCatalogVersion(versionId: string | null) {
  return useQuery({
    queryKey: ["catalog", "version", versionId],
    queryFn: ({ signal }) =>
      getJson<CatalogVersionDetail>(
        `/api/v1/catalog/versions/${encodeURIComponent(versionId ?? "")}`,
        signal,
      ),
    enabled: versionId !== null,
    staleTime: CATALOG_STALE_MS,
  });
}

export type JavaOverview = components["schemas"]["JavaOverview"];
export type ManagedRuntime = components["schemas"]["ManagedRuntimeResponse"];
export type AvailableJava = components["schemas"]["AvailableJava"];
export type DetectedJava = components["schemas"]["DetectedJavaResponse"];
export type InstallJob = components["schemas"]["InstallJobResponse"];
export type JavaRequirement = components["schemas"]["JavaRequirement"];

const JAVA_KEY = ["java"] as const;
export const INSTALL_REFRESH_MS = 1_000;
const FINISHED_PHASES: ReadonlySet<InstallJob["phase"]> = new Set(["done", "failed", "cancelled"]);

/** True once an installation (Java or server files) has ended, well or not. */
export function isFinished(job: Pick<InstallJob, "phase">): boolean {
  return FINISHED_PHASES.has(job.phase);
}

export function useJava() {
  return useQuery({
    queryKey: JAVA_KEY,
    queryFn: ({ signal }) => getJson<JavaOverview>("/api/v1/java", signal),
  });
}

/** Installed runtimes changed: refresh everything that shows them. */
export function useJavaChanged() {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: JAVA_KEY });
    void queryClient.invalidateQueries({ queryKey: ["catalog", "version"] });
    void queryClient.invalidateQueries({ queryKey: ["events"] });
  };
}

// Outside JAVA_KEY: refreshing the overview must not refetch the jobs.
const installKey = (jobId: string) => ["java-install", jobId] as const;

/** Polls one installation until it ends. */
export function useInstallJob(job: InstallJob) {
  return useQuery({
    queryKey: installKey(job.id),
    queryFn: ({ signal }) => getJson<InstallJob>(`/api/v1/java/installs/${job.id}`, signal),
    initialData: job,
    refetchInterval: (query) =>
      query.state.data && isFinished(query.state.data) ? false : INSTALL_REFRESH_MS,
  });
}

export function useStartJavaInstall() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (major: number) => sendJson<InstallJob>("POST", "/api/v1/java/installs", { major }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: JAVA_KEY });
    },
  });
}

export function useCancelJavaInstall() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (jobId: string) => sendJson<InstallJob>("DELETE", `/api/v1/java/installs/${jobId}`),
    onSuccess: (job) => {
      queryClient.setQueryData(installKey(job.id), job);
    },
  });
}

export function useRemoveJavaRuntime() {
  const changed = useJavaChanged();
  return useMutation({
    mutationFn: (runtimeId: string) => {
      const id = encodeURIComponent(runtimeId);
      return sendJson("DELETE", `/api/v1/java/runtimes/${id}?confirm=${id}`);
    },
    onSuccess: changed,
  });
}

export type ServerCreate = components["schemas"]["ServerCreateRequest"];
export type ServerInstall = components["schemas"]["ServerInstallResponse"];

const serverInstallKey = (serverId: string) => ["server-install", serverId] as const;

/** Servers changed: refresh the lists and the events that show them. */
function useServersChanged() {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: ["servers"] });
    void queryClient.invalidateQueries({ queryKey: ["events"] });
  };
}

/** Creates a server; the backend then installs its files in the background. */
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

// ---------------------------------------------------------------- Fallen Kingdom (ADR 0042)

export type FkView = components["schemas"]["FkView"];
/** Every field is in the answers (the request may leave out those with a default). */
export type FkTeam = Required<components["schemas"]["FkTeamBody"]>;
export type FkStep = components["schemas"]["FkStepView"];
export type FkGameAction = "start" | "pause" | "resume" | "stop";
const FK_REFRESH_MS = 5_000;

function fkKey(serverId: string) {
  return ["fallen-kingdom", serverId];
}

/** The game's set-up and its state read from the console (refreshed while the server runs). */
export function useFallenKingdom(server: ServerItem) {
  return useQuery({
    queryKey: [...fkKey(server.id), server.status],
    queryFn: ({ signal }) => getJson<FkView>(`/api/v1/servers/${server.id}/fk`, signal),
    refetchInterval: (query) => (server.running || query.state.data?.launching ? FK_REFRESH_MS : false),
  });
}

function useFkMutation<T, R = FkView>(serverId: string, send: (value: T) => Promise<R>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: send,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: fkKey(serverId) });
    },
  });
}

function fkPath(serverId: string, path: string) {
  return `/api/v1/servers/${serverId}/fk${path}` as const;
}

export function useFkTeams(serverId: string) {
  return useFkMutation(serverId, (body: { game_master: string | null; teams: FkTeam[] }) =>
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
  return useFkMutation(serverId, (expected: number) =>
    sendJson<FkView>("PUT", fkPath(serverId, "/players"), { expected_players: expected }),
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
  return useFkMutation(serverId, (confirm: string) =>
    sendJson<FkView>("POST", fkPath(serverId, "/replay"), { confirm }),
  );
}

export type ServerAction = "start" | "stop" | "restart";

/** Replaces one server in the cached list, then refreshes it from the backend. */
function useServerUpdated() {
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

export type ConsoleCommandResult = components["schemas"]["ConsoleCommandResult"];
export type ConsoleHistory = components["schemas"]["ConsoleHistoryResponse"];

function consoleHistoryKey(serverId: string) {
  return ["console-history", serverId];
}

/** Commands sent to this server's console, oldest first. */
export function useConsoleHistory(serverId: string) {
  return useQuery({
    queryKey: consoleHistoryKey(serverId),
    queryFn: ({ signal }) => getJson<ConsoleHistory>(`/api/v1/servers/${serverId}/console/commands`, signal),
    staleTime: Infinity, // only changes when a command is sent from here
  });
}

/** Writes one command on the server's console; "stop" stops it normally. */
export function useSendCommand(serverId: string) {
  const queryClient = useQueryClient();
  const updated = useServerUpdated();
  return useMutation({
    mutationFn: (command: string) =>
      sendJson<ConsoleCommandResult>("POST", `/api/v1/servers/${serverId}/console/commands`, { command }),
    onSuccess: (result) => {
      updated(result.server);
      // Recallable at once with ↑, before the history is fetched again.
      queryClient.setQueryData<ConsoleHistory>(consoleHistoryKey(serverId), (history) =>
        history ? { ...history, items: [...history.items, result.command] } : history,
      );
      void queryClient.invalidateQueries({ queryKey: consoleHistoryKey(serverId) });
    },
  });
}

export type ServerMetrics = components["schemas"]["ServerMetricsResponse"];
export type MetricSample = components["schemas"]["MetricSampleResponse"];

/** The backend measures every 5 s: follow at the same pace. */
export const METRICS_REFRESH_MS = 5_000;

/** CPU, memory and players of one server, with the last hour. */
export function useServerMetrics(serverId: string) {
  return useQuery({
    queryKey: ["server-metrics", serverId],
    queryFn: ({ signal }) => getJson<ServerMetrics>(`/api/v1/servers/${serverId}/metrics`, signal),
    refetchInterval: METRICS_REFRESH_MS,
  });
}

export type TpsMeasure = components["schemas"]["TpsResponse"];

/** Asks a running server for its ticks per second (a console command), then shows it. */
export function useMeasureTps(serverId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => sendJson<TpsMeasure>("POST", `/api/v1/servers/${serverId}/metrics/tps`),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["server-metrics", serverId] });
    },
  });
}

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

export type BackupList = components["schemas"]["BackupListResponse"];
export type BackupItem = components["schemas"]["BackupResponse"];
export type BackupJob = components["schemas"]["BackupJobResponse"];
export type BackupSchedule = components["schemas"]["BackupScheduleResponse"];

const BACKUP_JOB_REFRESH_MS = 1_000;
const BACKUPS_REFRESH_MS = 15_000; // automatic backups appear on their own

function serverBackupsKey(serverId: string) {
  return ["server-backups", serverId];
}

function jobActive(list: BackupList | undefined): boolean {
  const phase = list?.job?.phase;
  return phase === "queued" || phase === "saving" || phase === "archiving" || phase === "restoring";
}

/** Backups of a server, followed closely while one is being made or restored. */
export function useServerBackups(serverId: string) {
  const queryClient = useQueryClient();
  const changed = useServersChanged();
  return useQuery({
    queryKey: serverBackupsKey(serverId),
    queryFn: async ({ signal }) => {
      const before = queryClient.getQueryData<BackupList>(serverBackupsKey(serverId));
      const list = await getJson<BackupList>(`/api/v1/servers/${serverId}/backups`, signal);
      if (jobActive(before) && !jobActive(list)) changed(); // events, and a restored server
      return list;
    },
    refetchInterval: (query) => (jobActive(query.state.data) ? BACKUP_JOB_REFRESH_MS : BACKUPS_REFRESH_MS),
  });
}

function useBackupsChanged(serverId: string) {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: serverBackupsKey(serverId) });
    void queryClient.invalidateQueries({ queryKey: ["events"] });
  };
}

/** Starts a backup; a running server first saves its worlds. */
export function useCreateBackup(serverId: string) {
  const changed = useBackupsChanged(serverId);
  return useMutation({
    mutationFn: (label: string | null) =>
      sendJson<BackupJob>("POST", `/api/v1/servers/${serverId}/backups`, { label }),
    onSuccess: changed,
  });
}

/** Replaces the stopped server's folder by a backup: confirmed by its name. */
export function useRestoreBackup(serverId: string) {
  const changed = useBackupsChanged(serverId);
  return useMutation({
    mutationFn: ({ backupId, confirm }: { backupId: string; confirm: string }) =>
      sendJson<BackupJob>(
        "POST",
        `/api/v1/servers/${serverId}/backups/${backupId}/restore?confirm=${encodeURIComponent(confirm)}`,
      ),
    onSuccess: changed,
  });
}

/** Deletes a backup and its archive. */
export function useDeleteBackup(serverId: string) {
  const changed = useBackupsChanged(serverId);
  return useMutation({
    mutationFn: (backupId: string) =>
      sendJson("DELETE", `/api/v1/servers/${serverId}/backups/${backupId}?confirm=${backupId}`),
    onSuccess: changed,
  });
}

export function useSetBackupSchedule(serverId: string) {
  const changed = useBackupsChanged(serverId);
  return useMutation({
    mutationFn: (schedule: BackupSchedule) =>
      sendJson<BackupSchedule>("PUT", `/api/v1/servers/${serverId}/backups/schedule`, schedule),
    onSuccess: changed,
  });
}

export function backupDownloadUrl(serverId: string, backupId: string): string {
  return `/api/v1/servers/${serverId}/backups/${backupId}/download`;
}

export type ServerProperties = components["schemas"]["ServerPropertiesResponse"];
export type PropertyItem = components["schemas"]["PropertyResponse"];
export type PropertyCategory = components["schemas"]["PropertyCategory"];
export type PropertiesRequest = components["schemas"]["ServerPropertiesRequest"];

function serverPropertiesKey(serverId: string) {
  return ["server-properties", serverId];
}

/** The server's server.properties, key by key; only changes when saved from here or by Minecraft. */
export function useServerProperties(serverId: string) {
  return useQuery({
    queryKey: serverPropertiesKey(serverId),
    queryFn: ({ signal }) => getJson<ServerProperties>(`/api/v1/servers/${serverId}/properties`, signal),
  });
}

/** Writes changed keys; they apply at the server's next start. */
export function useUpdateProperties(serverId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (request: PropertiesRequest) =>
      sendJson<ServerProperties>("PUT", `/api/v1/servers/${serverId}/properties`, request),
    onSuccess: (properties) => {
      queryClient.setQueryData(serverPropertiesKey(serverId), properties);
      void queryClient.invalidateQueries({ queryKey: ["events"] });
    },
  });
}

export type ServerRecommendations = components["schemas"]["RecommendationsResponse"];
export type Recommendation = components["schemas"]["RecommendationResponse"];

function serverRecommendationsKey(serverId: string) {
  return ["server-recommendations", serverId];
}

/** Settings worth changing; read again when the server's state or configuration changes. */
export function useServerRecommendations(server: ServerItem) {
  return useQuery({
    queryKey: [...serverRecommendationsKey(server.id), server.status, server.updated_at],
    queryFn: ({ signal }) =>
      getJson<ServerRecommendations>(`/api/v1/servers/${server.id}/recommendations`, signal),
  });
}

/** Applies one recommendation, through the route that changes what it targets. */
export function useApplyRecommendation(serverId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (recommendation: Recommendation) => {
      if (recommendation.target === "server") {
        await sendJson<ServerItem>("PATCH", `/api/v1/servers/${serverId}`, recommendation.changes);
      } else {
        const changes = Object.fromEntries(
          Object.entries(recommendation.changes).map(([key, value]) => [key, String(value)]),
        );
        await sendJson<ServerProperties>("PUT", `/api/v1/servers/${serverId}/properties`, { changes, remove: [] });
      }
    },
    onSuccess: () => {
      for (const key of [["servers"], ["events"], serverPropertiesKey(serverId), serverRecommendationsKey(serverId)]) {
        void queryClient.invalidateQueries({ queryKey: key });
      }
    },
  });
}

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

export type ServerDiagnostics = components["schemas"]["DiagnosticsResponse"];
export type DiagnosticFinding = components["schemas"]["FindingResponse"];
export type FindingCode = components["schemas"]["FindingCode"];

const DIAGNOSTICS_RUNNING_REFRESH_MS = 30_000; // an overloaded server shows up while it runs

/** Probable causes of the last run's problems; read again when the server's state changes. */
export function useServerDiagnostics(server: ServerItem) {
  return useQuery({
    queryKey: ["server-diagnostics", server.id, server.status],
    queryFn: ({ signal }) => getJson<ServerDiagnostics>(`/api/v1/servers/${server.id}/diagnostics`, signal),
    refetchInterval: server.status === "running" ? DIAGNOSTICS_RUNNING_REFRESH_MS : false,
  });
}

// ------------------------------------------------------------------ modpacks (ADR 0025)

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

// --------------------------------------------------------------------------- remote access (ADR 0031)

export type RemoteSession = components["schemas"]["RemoteSessionResponse"];
export type RemoteStatus = components["schemas"]["RemoteStatusResponse"];
export type RemoteEnable = components["schemas"]["RemoteEnableResponse"];

export const REMOTE_SESSION_KEY = ["remote", "session"] as const;
const REMOTE_STATUS_KEY = ["remote", "status"] as const;

export function useRemoteSession() {
  return useQuery({
    queryKey: REMOTE_SESSION_KEY,
    queryFn: ({ signal }) => getJson<RemoteSession>("/api/v1/remote/session", signal),
    staleTime: 60_000,
  });
}

export function useRemoteStatus() {
  return useQuery({
    queryKey: REMOTE_STATUS_KEY,
    queryFn: ({ signal }) => getJson<RemoteStatus>("/api/v1/remote", signal),
  });
}

export function useRemoteLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { password: string; remember: boolean }) =>
      sendJson("POST", "/api/v1/remote/login", body),
    onSuccess: async () => {
      await queryClient.invalidateQueries(); // everything refused before can load now
    },
  });
}

export function useRemoteLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => sendJson("POST", "/api/v1/remote/logout"),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: REMOTE_SESSION_KEY });
    },
  });
}

export function useSetRemotePassword() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (password: string) => sendJson("PUT", "/api/v1/remote/password", { password }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: REMOTE_STATUS_KEY });
      notify({ title: "Mot de passe enregistré", description: "Les appareils connectés à distance ont été déconnectés." });
    },
  });
}

export function useEnableRemote() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => sendJson<RemoteEnable>("POST", "/api/v1/remote/enable"),
    onSuccess: (result) => {
      queryClient.setQueryData(REMOTE_STATUS_KEY, result.status);
      if (result.status.enabled) notify({ title: "Accès à distance activé" });
    },
  });
}

export function useDisableRemote() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => sendJson<RemoteStatus>("POST", "/api/v1/remote/disable"),
    onSuccess: (status) => {
      queryClient.setQueryData(REMOTE_STATUS_KEY, status);
      notify({ title: "Accès à distance coupé" });
    },
  });
}

// --------------------------------------------------------------------------- friends (ADR 0032)

export type Friends = components["schemas"]["FriendsResponse"];

export const FRIENDS_OPENING_REFRESH_MS = 3_000;

function friendsKey(serverId: string) {
  return ["friends", serverId];
}

/** The server's port on the box; asked again when the server's status changes. */
export function useFriends(server: ServerItem) {
  return useQuery({
    queryKey: [...friendsKey(server.id), server.status],
    queryFn: ({ signal }) => getJson<Friends>(`/api/v1/servers/${server.id}/friends`, signal),
    refetchInterval: (query) => (query.state.data?.state === "opening" ? FRIENDS_OPENING_REFRESH_MS : false),
  });
}

export function useSetFriends(serverId: string) {
  const queryClient = useQueryClient();
  const changed = useServersChanged();
  return useMutation({
    mutationFn: (open: boolean) => sendJson<Friends>("PUT", `/api/v1/servers/${serverId}/friends`, { open }),
    onSuccess: (friends) => {
      queryClient.setQueriesData({ queryKey: friendsKey(serverId) }, friends); // no flicker back
      void queryClient.invalidateQueries({ queryKey: friendsKey(serverId) });
      changed();
    },
  });
}

/** Windows asks the user first (UAC); only from this PC. */
export function useAllowFirewall(serverId: string) {
  return useMutation({
    mutationFn: () => sendJson("POST", `/api/v1/servers/${serverId}/friends/firewall`),
    onSuccess: () => {
      notify({ title: "Pare-feu Windows", description: "Le port du serveur est autorisé sur les réseaux privés." });
    },
  });
}

/** server.properties only if already loaded elsewhere (the Players or Settings tab): no request. */
export function useLoadedServerProperties(serverId: string) {
  return useQuery({
    queryKey: serverPropertiesKey(serverId),
    queryFn: ({ signal }) => getJson<ServerProperties>(`/api/v1/servers/${serverId}/properties`, signal),
    enabled: false,
  });
}

// --------------------------------------------------------------------------- players' statistics (ADR 0033)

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

// --------------------------------------------------------------------------- transfer (ADR 0035)

export type ExportJob = components["schemas"]["ExportJobResponse"];
export type ImportJob = components["schemas"]["ImportJobResponse"];
export type ImportAdjustment = components["schemas"]["AdjustmentResponse"];

const TRANSFER_REFRESH_MS = 1_000;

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
    mutationFn: () => sendJson<ExportJob>("POST", `/api/v1/servers/${serverId}/export`),
    onSuccess: (job) => {
      queryClient.setQueryData(serverExportKey(serverId), job);
      void queryClient.invalidateQueries({ queryKey: ["server-backups", serverId] });
      void queryClient.invalidateQueries({ queryKey: ["events"] });
    },
  });
}

export function exportFileUrl(serverId: string): string {
  return `/api/v1/servers/${serverId}/export/file`;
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

// ----------------------------------------------------------- players' mods (ADR 0037)

export type ShareView = components["schemas"]["ShareViewResponse"];
export type ShareItem = components["schemas"]["ShareItemResponse"];
export type ShareJob = components["schemas"]["ShareJobResponse"];
export type ShareFormat = components["schemas"]["ShareFormat"];

const shareKey = (serverId: string) => ["server-share", serverId] as const;
const shareJobKey = (serverId: string) => ["server-share-job", serverId] as const;

/** The mods the players need, read again each time the share opens. */
export function useModShare(serverId: string) {
  return useQuery({
    queryKey: shareKey(serverId),
    queryFn: ({ signal }) => getJson<ShareView>(`/api/v1/servers/${serverId}/share`, signal),
    staleTime: 0,
    gcTime: 0,
  });
}

/** The last preparation of the players' file, followed closely while it runs. */
export function useShareJob(serverId: string) {
  return useQuery({
    queryKey: shareJobKey(serverId),
    queryFn: ({ signal }) => getJson<ShareJob | null>(`/api/v1/servers/${serverId}/share/job`, signal),
    refetchInterval: (query) => (query.state.data?.phase === "preparing" ? TRANSFER_REFRESH_MS : false),
  });
}

/** Prepares the .mrpack or the .zip, leaving out the unchecked mods. */
export function useStartShare(serverId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { format: ShareFormat; excluded: string[] }) =>
      sendJson<ShareJob>("POST", `/api/v1/servers/${serverId}/share`, body),
    onSuccess: (job) => {
      queryClient.setQueryData(shareJobKey(serverId), job);
    },
  });
}

export function shareFileUrl(serverId: string): string {
  return `/api/v1/servers/${serverId}/share/file`;
}
