import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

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
