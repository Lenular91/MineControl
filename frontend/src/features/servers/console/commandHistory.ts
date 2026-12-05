/**
 * ↑/↓ in the command field, as in a terminal: ↑ recalls older commands, ↓
 * newer ones, and going past the newest gives back what was being typed.
 */

/** The commands to walk through: oldest first, without repeats in a row. */
export function recallable(commands: readonly string[]): string[] {
  return commands.filter((command, index) => index === 0 || command !== commands[index - 1]);
}

export interface Recall {
  index: number | null; // position in the history, null: the line being typed
  draft: string; // what was being typed before walking the history
}

/** The new position and the text to show, or null if nothing changes. */
export function step(
  history: readonly string[],
  recall: Recall,
  value: string,
  direction: "older" | "newer",
): { recall: Recall; value: string } | null {
  if (history.length === 0) return null;
  if (direction === "older") {
    if (recall.index === null) {
      const index = history.length - 1;
      return { recall: { index, draft: value }, value: history[index] ?? "" };
    }
    if (recall.index === 0) return null;
    const index = recall.index - 1;
    return { recall: { ...recall, index }, value: history[index] ?? "" };
  }
  if (recall.index === null) return null;
  if (recall.index >= history.length - 1) {
    return { recall: { index: null, draft: "" }, value: recall.draft };
  }
  const index = recall.index + 1;
  return { recall: { ...recall, index }, value: history[index] ?? "" };
}
