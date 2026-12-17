import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson } from "@/api/client";
import { type components } from "@/api/schema";

import { TRANSFER_REFRESH_MS } from "./transfer";

export type ShareView = components["schemas"]["ShareViewResponse"];
export type ShareItem = components["schemas"]["ShareItemResponse"];
export type ShareJob = components["schemas"]["ShareJobResponse"];
export type ShareFormat = components["schemas"]["ShareFormat"];

const shareKey = (serverId: string) => ["server-share", serverId] as const;
const shareJobKey = (serverId: string) => ["server-share-job", serverId] as const;

/** The mods the players need, read again each time the share opens. */
export function useModShare(serverId: string) {
  return useQuery({
    queryKey: shareKey(serverId),
    queryFn: ({ signal }) => getJson<ShareView>(`/api/v1/servers/${serverId}/share`, signal),
    staleTime: 0,
    gcTime: 0,
  });
}

/** The last preparation of the players' file, followed closely while it runs. */
export function useShareJob(serverId: string) {
  return useQuery({
    queryKey: shareJobKey(serverId),
    queryFn: ({ signal }) => getJson<ShareJob | null>(`/api/v1/servers/${serverId}/share/job`, signal),
    refetchInterval: (query) => (query.state.data?.phase === "preparing" ? TRANSFER_REFRESH_MS : false),
  });
}

/** Prepares the .mrpack or the .zip, leaving out the unchecked mods. */
export function useStartShare(serverId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { format: ShareFormat; excluded: string[] }) =>
      sendJson<ShareJob>("POST", `/api/v1/servers/${serverId}/share`, body),
    onSuccess: (job) => {
      queryClient.setQueryData(shareJobKey(serverId), job);
    },
  });
}

export function shareFileUrl(serverId: string): string {
  return `/api/v1/servers/${serverId}/share/file`;
}
