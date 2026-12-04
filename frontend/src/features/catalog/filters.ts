import type { CatalogVersion } from "@/api/queries";

export type ChannelFilter = "release" | "snapshot" | "all";

export interface VersionFilters {
  channel: ChannelFilter;
  historical: boolean;
  paperOnly: boolean;
  search: string;
}

export const DEFAULT_FILTERS: VersionFilters = {
  channel: "release",
  historical: false,
  paperOnly: false,
  search: "",
};

export function filterVersions(versions: readonly CatalogVersion[], filters: VersionFilters): CatalogVersion[] {
  const needle = filters.search.trim().toLocaleLowerCase("fr-FR");
  return versions.filter(
    (version) =>
      (filters.channel === "all" || version.channel === filters.channel) &&
      (filters.historical || !version.historical) &&
      (!filters.paperOnly || version.paper === true) &&
      version.id.toLocaleLowerCase("fr-FR").includes(needle),
  );
}
