import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson } from "@/api/client";
import { type components } from "@/api/schema";

import { type ServerItem } from "./overview";

export type Vitals = components["schemas"]["VitalsResponse"];
export type VitalsSample = components["schemas"]["VitalsSampleResponse"];
export type VitalsSettings = components["schemas"]["VitalsSettingsModel"];
export type VitalsDetails = components["schemas"]["VitalsDetailsResponse"];
export type VitalsChecks = components["schemas"]["VitalsChecksResponse"];
export type Slowdown = components["schemas"]["SlowdownResponse"];
export type Anomaly = components["schemas"]["AnomalyResponse"];
export type AnomalyCode = components["schemas"]["AnomalyCode"];
export type Missing = components["schemas"]["Missing"];

const DETAILS_REFRESH_MS = 5_000;
const CHECKS_REFRESH_MS = 30_000;
const IDLE_REFRESH_MS = 15_000;
const FIRST_REFRESH_MS = 3_000;

function vitalsKey(serverId: string) {
  return ["server-vitals", serverId];
}

/** As often as the server is measured, and less when there is nothing to measure. */
function refreshEvery(vitals: Vitals | undefined): number {
  if (!vitals || vitals.settings.level === "off" || vitals.status === "stopped") return IDLE_REFRESH_MS;
  if (vitals.samples.length < 2) return FIRST_REFRESH_MS;
  return vitals.settings.interval_seconds * 1000;
}

export function useVitals(serverId: string) {
  return useQuery({
    queryKey: vitalsKey(serverId),
    queryFn: ({ signal }) => getJson<Vitals>(`/api/v1/servers/${serverId}/vitals`, signal),
    refetchInterval: (query) => refreshEvery(query.state.data),
  });
}

/** Asked to the server itself: only while the advanced part is on the screen. */
export function useVitalsDetails(serverId: string) {
  return useQuery({
    queryKey: [...vitalsKey(serverId), "details"],
    queryFn: ({ signal }) => getJson<VitalsDetails>(`/api/v1/servers/${serverId}/vitals/details`, signal),
    refetchInterval: DETAILS_REFRESH_MS,
  });
}

export function useVitalsChecks(server: ServerItem) {
  return useQuery({
    queryKey: [...vitalsKey(server.id), "checks", server.status],
    queryFn: ({ signal }) => getJson<VitalsChecks>(`/api/v1/servers/${server.id}/vitals/checks`, signal),
    refetchInterval: CHECKS_REFRESH_MS,
    placeholderData: (previous) => previous,
  });
}

export function useSaveVitalsSettings(serverId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (settings: VitalsSettings) =>
      sendJson<VitalsSettings>("PUT", `/api/v1/servers/${serverId}/vitals/settings`, settings),
    onSuccess: (settings) => {
      queryClient.setQueryData<Vitals>(vitalsKey(serverId), (known) => known && { ...known, settings });
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: vitalsKey(serverId) }),
  });
}
