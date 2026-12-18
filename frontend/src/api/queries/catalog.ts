import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson } from "@/api/client";
import { type components } from "@/api/schema";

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
