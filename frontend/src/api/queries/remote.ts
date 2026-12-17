import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson } from "@/api/client";
import { type components } from "@/api/schema";
import { notify } from "@/lib/notify";

export type RemoteSession = components["schemas"]["RemoteSessionResponse"];
export type RemoteStatus = components["schemas"]["RemoteStatusResponse"];
export type RemoteEnable = components["schemas"]["RemoteEnableResponse"];

export const REMOTE_SESSION_KEY = ["remote", "session"] as const;
const REMOTE_STATUS_KEY = ["remote", "status"] as const;

export function useRemoteSession() {
  return useQuery({
    queryKey: REMOTE_SESSION_KEY,
    queryFn: ({ signal }) => getJson<RemoteSession>("/api/v1/remote/session", signal),
    staleTime: 60_000,
  });
}

export function useRemoteStatus() {
  return useQuery({
    queryKey: REMOTE_STATUS_KEY,
    queryFn: ({ signal }) => getJson<RemoteStatus>("/api/v1/remote", signal),
  });
}

export function useRemoteLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { password: string; remember: boolean }) =>
      sendJson("POST", "/api/v1/remote/login", body),
    onSuccess: async () => {
      await queryClient.invalidateQueries(); // everything refused before can load now
    },
  });
}

export function useRemoteLogout() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => sendJson("POST", "/api/v1/remote/logout"),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: REMOTE_SESSION_KEY });
    },
  });
}

export function useSetRemotePassword() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (password: string) => sendJson("PUT", "/api/v1/remote/password", { password }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: REMOTE_STATUS_KEY });
      notify({ title: "Mot de passe enregistré", description: "Les appareils connectés à distance ont été déconnectés." });
    },
  });
}

export function useEnableRemote() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => sendJson<RemoteEnable>("POST", "/api/v1/remote/enable"),
    onSuccess: (result) => {
      queryClient.setQueryData(REMOTE_STATUS_KEY, result.status);
      if (result.status.enabled) notify({ title: "Accès à distance activé" });
    },
  });
}

export function useDisableRemote() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => sendJson<RemoteStatus>("POST", "/api/v1/remote/disable"),
    onSuccess: (status) => {
      queryClient.setQueryData(REMOTE_STATUS_KEY, status);
      notify({ title: "Accès à distance coupé" });
    },
  });
}
