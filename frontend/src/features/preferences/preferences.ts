import { useSyncExternalStore } from "react";

// Only allow known values, the first is the default. No server data, paths, credentials or arbitrary CSS.
const choices = {
  theme: ["sakura", "dusk", "aurora", "obsidian"],
  accent: ["auto", "violet", "blue", "cyan", "mint", "honey", "coral", "pink", "silver"],
  density: ["comfortable", "compact"],
  scale: [100, 90, 110, 120],
  corners: ["soft", "square", "round"],
  wide: [false, true],
  collapsed: [false, true],
  reduceMotion: [false, true],
  banner: [true, false],
  rememberVisits: [true, false],
  serverView: ["grid", "list"],
  serverSort: ["default", "name", "recent"],
  first: ["servers", "system"],
  events: [true, false],
  resources: [true, false],
  chart: [true, false],
  host: [true, false],
  logSize: [12, 13, 14, 16],
  logSpacing: ["normal", "tight", "loose"],
  wrap: [true, false],
  hideAddress: [false, true],
  hidePath: [false, true],
} as const;

export type Preferences = { -readonly [K in keyof typeof choices]: (typeof choices)[K][number] };
export type Theme = Preferences["theme"];
export type Accent = Exclude<Preferences["accent"], "auto">;

/** Server covers are stored under these ids too: an id never changes, its name can. */
export const themes: Record<Theme, { name: string; accent: Accent }> = {
  sakura: { name: "Hanami", accent: "pink" },
  dusk: { name: "Crépuscule", accent: "violet" },
  aurora: { name: "Boréal", accent: "mint" },
  obsidian: { name: "Obsidienne", accent: "silver" },
};

const KEY = "minecontrol.appearance.v2";
const OLD_KEY = "minecontrol.appearance.v1";
const keys = Object.keys(choices) as (keyof Preferences)[];

function decode(raw: string | null): Preferences {
  let obj: unknown;
  try {
    obj = JSON.parse(raw ?? "{}");
  } catch {
    obj = null;
  }
  return Object.fromEntries(keys.map((key) => {
    const values: readonly unknown[] = choices[key];
    const value: unknown = obj && typeof obj === "object" && Object.hasOwn(obj, key)
      ? Reflect.get(obj, key)
      : undefined;
    return [key, values.includes(value) ? value : values[0]];
  })) as Preferences;
}

export const defaults = decode(null);

export function currentAccent(prefs: Preferences): Accent {
  return prefs.accent === "auto" ? themes[prefs.theme].accent : prefs.accent;
}

function apply(prefs: Preferences) {
  const root = document.documentElement;
  root.dataset.theme = prefs.theme;
  root.dataset.accent = currentAccent(prefs);
  root.dataset.density = prefs.density;
  root.dataset.corners = prefs.corners;
  root.dataset.motion = prefs.reduceMotion ? "reduce" : "system";
  root.style.setProperty("--log-size", String(prefs.logSize) + "px");
  root.style.setProperty("--log-height", { tight: "1.35", normal: "1.65", loose: "2" }[prefs.logSpacing]);
  root.style.setProperty("--log-wrap", prefs.wrap ? "pre-wrap" : "pre");
  root.style.fontSize = String(prefs.scale) + "%";
}

/** Any change saves every value: under the old key, "dusk" was the default theme more often than a choice. */
function read(): Preferences {
  const raw = localStorage.getItem(KEY);
  if (raw !== null) return decode(raw);
  const old = decode(localStorage.getItem(OLD_KEY));
  return old.theme === "dusk" ? { ...old, theme: defaults.theme } : old;
}

const listeners = new Set<() => void>();
let state = { prefs: defaults, saved: true };

function publish(prefs: Preferences, saved: boolean) {
  state = { prefs, saved };
  apply(prefs);
  listeners.forEach((listener) => { listener(); });
}

function load() {
  try {
    publish(read(), true);
  } catch {
    publish(state.prefs, false);
  }
}

// Apply before React mounts (including the remote login page and modal portals).
export function initializePreferences() {
  load();
  window.addEventListener("storage", (event) => {
    if (event.key === KEY || event.key === null) load();
  });
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

export function usePreferences() {
  return useSyncExternalStore(subscribe, () => state);
}

export function updatePreferences(changes: Partial<Preferences>) {
  const prefs = { ...state.prefs, ...changes };
  try {
    localStorage.setItem(KEY, JSON.stringify(prefs));
  } catch {
    publish(prefs, false);
    return;
  }
  publish(prefs, true);
}

const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
function subscribeMotion(listener: () => void) {
  motion.addEventListener("change", listener);
  return () => { motion.removeEventListener("change", listener); };
}

export function useReducedMotion() {
  const system = useSyncExternalStore(subscribeMotion, () => motion.matches);
  return usePreferences().prefs.reduceMotion || system;
}
