import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson } from "@/api/client";
import { type components } from "@/api/schema";

import { type ServerItem } from "./overview";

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
      void queryClient.invalidateQueries({ queryKey: ["server-worlds", serverId] });
      void queryClient.invalidateQueries({ queryKey: ["fallen-kingdom", serverId] });
      void queryClient.invalidateQueries({ queryKey: ["pregen", serverId] });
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
