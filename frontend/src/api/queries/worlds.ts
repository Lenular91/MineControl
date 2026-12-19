import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson, uploadFile } from "@/api/client";
import type { components } from "@/api/schema";

export type World = components["schemas"]["World"];
type WorldLibrary = components["schemas"]["WorldLibrary"];
type Created = components["schemas"]["WorldCreated"];
type WorldAction =
  | { kind: "duplicate"; name: string; source: string }
  | { kind: "import"; name: string; file: File; progress: (sent: number, total: number) => void }
  | { kind: "select"; name: string; current: string };

export function useWorlds(serverId: string, status: string) {
  return useQuery({
    queryKey: ["server-worlds", serverId, status],
    queryFn: ({ signal }) => getJson<WorldLibrary>(`/api/v1/servers/${serverId}/worlds`, signal),
    refetchInterval: (query) => query.state.data?.busy ? 1500 : false,
    staleTime: 0,
  });
}

export function useChangeWorld(serverId: string) {
  const cache = useQueryClient();
  const base = `/api/v1/servers/${serverId}/worlds` as const;
  return useMutation({
    mutationKey: ["change-world", serverId],
    mutationFn: async (action: WorldAction): Promise<Created | undefined> => {
      const { name } = action;
      switch (action.kind) {
        case "duplicate":
          return sendJson<Created>("POST", `${base}/duplicate`, { name, source: action.source });
        case "select":
          return sendJson("PUT", `${base}/current`, { name, expected_current: action.current });
        case "import": {
          const params = new URLSearchParams({ name, size: String(action.file.size) });
          return uploadFile(`${base}/import?${params.toString()}`, action.file, action.progress) as Promise<Created>;
        }
      }
    },
    onSettled: async () => {
      for (const key of ["fallen-kingdom", "server-files", "server-file", "server-properties", "server-datapacks", "server-stats", "pregen"]) {
        void cache.invalidateQueries({ queryKey: [key, serverId] });
      }
      void cache.invalidateQueries({ queryKey: ["events"] });
      await cache.invalidateQueries({ queryKey: ["server-worlds", serverId] });
    },
  });
}
