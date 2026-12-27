import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson } from "@/api/client";
import { type components } from "@/api/schema";

export type Discord = components["schemas"]["DiscordResponse"];
export type DiscordOptions = components["schemas"]["DiscordOptionsRequest"];

function discordKey(serverId: string) {
  return ["discord", serverId];
}

/** What the server writes on Discord (ADR 0075); never the webhook's link. */
export function useDiscord(serverId: string) {
  return useQuery({
    queryKey: discordKey(serverId),
    queryFn: ({ signal }) => getJson<Discord>(`/api/v1/servers/${serverId}/discord`, signal),
    refetchInterval: 10_000,
  });
}

function useDiscordChange<T = void>(
  serverId: string,
  method: "PUT" | "PATCH" | "DELETE" | "POST",
  path = "",
  body: (value: T) => unknown = () => undefined,
) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (value: T) => sendJson<Discord>(method, `/api/v1/servers/${serverId}/discord${path}`, body(value)),
    onSuccess: (discord) => { queryClient.setQueryData(discordKey(serverId), discord); },
    onError: () => queryClient.invalidateQueries({ queryKey: discordKey(serverId) }),
  });
}

export function useConnectDiscord(serverId: string) {
  return useDiscordChange<string>(serverId, "PUT", "", (url) => ({ url }));
}

export function useSetDiscord(serverId: string) {
  return useDiscordChange<DiscordOptions>(serverId, "PATCH", "", (options) => options);
}

export function useDisconnectDiscord(serverId: string) {
  return useDiscordChange(serverId, "DELETE");
}

export function usePublishResults(serverId: string) {
  return useDiscordChange(serverId, "POST", "/results");
}
