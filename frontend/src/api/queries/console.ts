import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { getJson, sendJson } from "@/api/client";
import { type components } from "@/api/schema";

import { useServerUpdated } from "./servers";

export type ConsoleCommandResult = components["schemas"]["ConsoleCommandResult"];
export type ConsoleHistory = components["schemas"]["ConsoleHistoryResponse"];

function consoleHistoryKey(serverId: string) {
  return ["console-history", serverId];
}

/** Commands sent to this server's console, oldest first. */
export function useConsoleHistory(serverId: string) {
  return useQuery({
    queryKey: consoleHistoryKey(serverId),
    queryFn: ({ signal }) => getJson<ConsoleHistory>(`/api/v1/servers/${serverId}/console/commands`, signal),
    staleTime: Infinity, // only changes when a command is sent from here
  });
}

/** Writes one command on the server's console; "stop" stops it normally. */
export function useSendCommand(serverId: string) {
  const queryClient = useQueryClient();
  const updated = useServerUpdated();
  return useMutation({
    mutationFn: (command: string) =>
      sendJson<ConsoleCommandResult>("POST", `/api/v1/servers/${serverId}/console/commands`, { command }),
    onSuccess: (result) => {
      updated(result.server);
      // Recallable at once with ↑, before the history is fetched again.
      queryClient.setQueryData<ConsoleHistory>(consoleHistoryKey(serverId), (history) =>
        history ? { ...history, items: [...history.items, result.command] } : history,
      );
      void queryClient.invalidateQueries({ queryKey: consoleHistoryKey(serverId) });
    },
  });
}
