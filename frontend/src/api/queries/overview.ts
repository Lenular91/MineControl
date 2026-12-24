import { useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson } from "@/api/client";
import { type components } from "@/api/schema";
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

/** Known only once the system has answered: until then, neither Windows nor Linux. */
export function useOsName(): string | undefined {
  return useSystem().data?.os.name;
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
