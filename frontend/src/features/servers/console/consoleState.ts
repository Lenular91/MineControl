/**
 * What the console shows, built from the messages of
 * `/ws/servers/{id}/console` (see backend `api/console_ws.py`).
 *
 * Lines are only ever displayed as text, never as HTML.
 */

/** Lines kept on screen, as the backend keeps per server. */
export const MAX_LINES = 2000;

export type ConsoleSource = "memory" | "log_file" | "none";
export type LineLevel = "info" | "warn" | "error" | "command";

interface WireLine {
  seq: number;
  text: string;
}

export type ConsoleMessage =
  | { type: "snapshot"; run: number; live: boolean; after: number; source: ConsoleSource; lines: WireLine[] }
  | { type: "lines"; run: number; live: boolean; after: number; lines: WireLine[] }
  | { type: "error"; code: string; message: string };

export interface ShownLine {
  key: number; // stable React key, unique for the page's life
  text: string;
  level: LineLevel;
}

export interface ConsoleState {
  received: boolean; // a first snapshot arrived
  run: number;
  live: boolean;
  source: ConsoleSource;
  lines: ShownLine[];
  nextKey: number;
}

export const initialConsole: ConsoleState = {
  received: false,
  run: 0,
  live: false,
  source: "none",
  lines: [],
  nextKey: 1,
};

// The level is in the prefix ending with "]:": "[12:00:00] [Server thread/WARN]: …"
// (vanilla), "[12:00:00 WARN]: …" (Paper), "[12:00:00] [main/ERROR] [mod]: …".
const LEVEL = /[/ [](WARN(?:ING)?|ERROR|SEVERE|FATAL)\]/;

/** A line's level; a line not starting with "[" (a stack trace) continues the previous one. */
export function lineLevel(text: string, previous: LineLevel = "info"): LineLevel {
  if (text.startsWith("> ")) return "command"; // echo of a command sent from MineControl
  if (text.startsWith("WARNING: ")) return "warn"; // printed by Java itself
  if (text.startsWith("ERROR: ")) return "error";
  const end = text.indexOf("]:");
  const match = end > 0 ? LEVEL.exec(text.slice(0, end + 1)) : null;
  if (match) return match[1]?.startsWith("WARN") ? "warn" : "error";
  if (!text.startsWith("[") && (previous === "warn" || previous === "error")) return previous;
  return "info";
}

function shown(state: ConsoleState, base: ShownLine[], lines: WireLine[]): Pick<ConsoleState, "lines" | "nextKey"> {
  let key = state.nextKey;
  let previous = base.at(-1)?.level ?? "info";
  const added = lines.map((line) => {
    const level = lineLevel(line.text, previous === "command" ? "info" : previous);
    previous = level;
    return { key: key++, text: line.text, level };
  });
  const all = base.length === 0 ? added : [...base, ...added];
  return { lines: all.length > MAX_LINES ? all.slice(-MAX_LINES) : all, nextKey: key };
}

/** The state after one message; errors are handled by the connection, not here. */
export function applyMessage(state: ConsoleState, message: ConsoleMessage): ConsoleState {
  switch (message.type) {
    case "snapshot":
      return {
        ...state,
        ...shown(state, [], message.lines),
        received: true,
        run: message.run,
        live: message.live,
        source: message.source,
      };
    case "lines":
      return { ...state, ...shown(state, state.lines, message.lines), run: message.run, live: message.live };
    case "error":
      return state;
  }
}
