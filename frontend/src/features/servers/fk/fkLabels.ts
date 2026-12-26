import type { FkView } from "@/api/queries";

/** The plugin's colours: what the user reads, and a swatch. */
export const COLOR_LABELS: Record<string, { label: string; swatch: string }> = {
  rouge: { label: "Rouge", swatch: "#e5484d" },
  bleu: { label: "Bleu", swatch: "#3e63dd" },
  vert: { label: "Vert", swatch: "#30a46c" },
  jaune: { label: "Jaune", swatch: "#f5d90a" },
  violet: { label: "Violet", swatch: "#8e4ec6" },
  orange: { label: "Orange", swatch: "#f76b15" },
  cyan: { label: "Cyan", swatch: "#00a2c7" },
  rose: { label: "Rose", swatch: "#e93d82" },
  aqua: { label: "Aqua", swatch: "#12a594" },
  lime: { label: "Lime", swatch: "#99d52a" },
  magenta: { label: "Magenta", swatch: "#d6409f" },
  blanc: { label: "Blanc", swatch: "#eeeeee" },
  noir: { label: "Noir", swatch: "#111111" },
  gris: { label: "Gris", swatch: "#8b8d98" },
};

export const GROUP_LABELS: Record<FkView["rule_specs"][number]["group"], string> = {
  calendrier: "Calendrier",
  assauts: "Assauts",
  combat: "Combat",
  divers: "Divers",
};

// Same values as the backend (services/fk_commands.py, PRESETS).
export const PRESETS: Record<"classique" | "rapide", { label: string; rules: Record<string, number> }> = {
  classique: { label: "Classique", rules: { pvpCap: 2, netherCap: 3, tntCap: 4, endCap: 5, dayDuration: 20 } },
  rapide: { label: "Rapide", rules: { pvpCap: 1, netherCap: 2, tntCap: 2, endCap: 3, dayDuration: 10 } },
};

/** The day each phase opens, from the rules MineControl sets (unset: the plugin's own). */
export const TIMELINE: readonly { rule: string; label: string }[] = [
  { rule: "pvpCap", label: "PvP" },
  { rule: "netherCap", label: "Nether" },
  { rule: "tntCap", label: "Assauts" },
  { rule: "endCap", label: "End" },
];

/** « Jour 2 », « En pause · jour 3 », « Partie pas encore lancée », « État inconnu ». */
export function liveText(live: FkView["live"]): string {
  switch (live.phase) {
    case "unknown":
      return "État inconnu";
    case "waiting":
      return "Partie pas encore lancée";
    case "starting":
      return "Démarrage de la partie…";
    case "started":
      return live.day === null ? "Partie en cours" : `Jour ${String(live.day)}`;
    case "paused":
      return live.day === null ? "Partie en pause" : `En pause · jour ${String(live.day)}`;
  }
}

/** The tab's section where the scores are: the end of a game opens it. */
export const REPORTS_SECTION = 7;

/** The game is set up or launched: « Préparer » and « Lancer » are over. */
export function gameUnderway(live: FkView["live"]): boolean {
  return live.phase === "starting" || live.phase === "started" || live.phase === "paused";
}
