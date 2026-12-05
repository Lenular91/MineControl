import { useEffect, useReducer, useState } from "react";

import {
  applyMessage,
  initialConsole,
  type ConsoleMessage,
  type ConsoleState,
} from "@/features/servers/console/consoleState";

/** connecting: first connection; reconnecting: lost, trying again; not_found: gave up. */
export type Connection = "connecting" | "open" | "reconnecting" | "not_found";

const RETRY_MIN_MS = 500;
const RETRY_MAX_MS = 5_000;

function consoleUrl(serverId: string, position: { run: number; after: number } | null): string {
  const scheme = window.location.protocol === "https:" ? "wss" : "ws";
  const query = position ? `?run=${String(position.run)}&after=${String(position.after)}` : "";
  return `${scheme}://${window.location.host}/ws/servers/${serverId}/console${query}`;
}

function parse(data: unknown): ConsoleMessage | null {
  if (typeof data !== "string") return null;
  try {
    const message = JSON.parse(data) as ConsoleMessage;
    return typeof message === "object" && "type" in message ? message : null;
  } catch {
    return null;
  }
}

/**
 * Follows a server's console output, reconnecting on its own: after a
 * reconnection only the missed lines are sent (the backend resumes from the
 * last line received).
 */
export function useServerConsole(serverId: string): { console: ConsoleState; connection: Connection } {
  const [state, dispatch] = useReducer(applyMessage, initialConsole);
  const [connection, setConnection] = useState<Connection>("connecting");

  useEffect(() => {
    let socket: WebSocket | null = null;
    let retry: number | undefined;
    let attempts = 0;
    let stopped = false;
    let position: { run: number; after: number } | null = null;

    const connect = () => {
      const current = new WebSocket(consoleUrl(serverId, position));
      socket = current;
      current.onmessage = (event) => {
        const message = parse(event.data);
        if (!message) return;
        if (message.type === "error") {
          stopped = true;
          setConnection("not_found");
          return;
        }
        attempts = 0;
        position = { run: message.run, after: message.after };
        setConnection("open");
        dispatch(message);
      };
      current.onclose = () => {
        if (stopped || socket !== current) return;
        setConnection("reconnecting");
        const delay = Math.min(RETRY_MIN_MS * 2 ** attempts, RETRY_MAX_MS);
        attempts += 1;
        retry = window.setTimeout(connect, delay);
      };
    };
    connect();

    return () => {
      stopped = true;
      window.clearTimeout(retry);
      socket?.close();
    };
  }, [serverId]);

  return { console: state, connection };
}
