import { useQuery } from "@tanstack/react-query";

import { getJson } from "@/api/client";
import type { components } from "@/api/schema";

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

export function useServers() {
  return useQuery({
    queryKey: ["servers"],
    queryFn: ({ signal }) => getJson<ServerList>("/api/v1/servers", signal),
    refetchInterval: SERVERS_REFRESH_MS,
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
