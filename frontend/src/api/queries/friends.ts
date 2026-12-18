import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson } from "@/api/client";
import { type components } from "@/api/schema";
import { notify } from "@/lib/notify";

import { type ServerItem } from "./overview";
import { useServersChanged } from "./servers";

export type Friends = components["schemas"]["FriendsResponse"];

export const FRIENDS_OPENING_REFRESH_MS = 3_000;

export function friendsKey(serverId: string) {
  return ["friends", serverId];
}

/** The server's port on the box; asked again when the server's status changes. */
export function useFriends(server: ServerItem) {
  return useQuery({
    queryKey: [...friendsKey(server.id), server.status],
    queryFn: ({ signal }) => getJson<Friends>(`/api/v1/servers/${server.id}/friends`, signal),
    refetchInterval: (query) =>
      query.state.data?.state === "opening" ? FRIENDS_OPENING_REFRESH_MS : 10_000,
  });
}

export function useSetFriends(serverId: string) {
  const queryClient = useQueryClient();
  const changed = useServersChanged();
  return useMutation({
    mutationFn: (choice: "closed" | "friends" | "public") =>
      sendJson<Friends>("PUT", `/api/v1/servers/${serverId}/friends`,
        choice === "public" ? { open: true, allow_public: true } : { open: choice === "friends" }),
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
