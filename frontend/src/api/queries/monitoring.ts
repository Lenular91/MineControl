import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson } from "@/api/client";
import { type components } from "@/api/schema";

import { type ServerItem } from "./overview";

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
