import { beforeEach, describe, expect, test, vi } from "vitest";

const KEY = "minecontrol.appearance.v2";
const OLD_KEY = "minecontrol.appearance.v1";

let stored: Map<string, string>;
let root: { dataset: Record<string, string>; style: { setProperty: () => void; fontSize?: string } };

/** The module keeps its state and applies it to the page: a new copy for each browser start. */
async function start() {
  vi.resetModules();
  const preferences = await import("./preferences");
  preferences.initializePreferences();
  return preferences;
}

function saved(key: string): Record<string, unknown> | null {
  return JSON.parse(stored.get(key) ?? "null") as Record<string, unknown> | null;
}

beforeEach(() => {
  stored = new Map();
  root = { dataset: {}, style: { setProperty: () => undefined } };
  vi.stubGlobal("localStorage", {
    getItem: (key: string) => stored.get(key) ?? null,
    setItem: (key: string, value: string) => { stored.set(key, value); },
  });
  vi.stubGlobal("window", {
    addEventListener: () => undefined,
    matchMedia: () => ({ matches: false, addEventListener: () => undefined }),
  });
  vi.stubGlobal("document", { documentElement: root });
});

describe("the default theme", () => {
  test("is Hanami, with its cherry pink", async () => {
    const { defaults, themes } = await start();

    expect(root.dataset.theme).toBe("sakura");
    expect(root.dataset.accent).toBe("pink");
    expect(themes[defaults.theme].name).toBe("Hanami");
  });

  test("is the first one offered", async () => {
    const { themes } = await start();

    expect(Object.keys(themes)[0]).toBe("sakura");
  });
});

describe("the choices saved before Hanami", () => {
  test("the old default theme, saved without being chosen, becomes Hanami", async () => {
    stored.set(OLD_KEY, JSON.stringify({ theme: "dusk", accent: "auto", scale: 110, hidePath: true }));

    const { currentAccent, defaults, updatePreferences } = await start();

    expect(root.dataset.theme).toBe("sakura");
    expect(root.style.fontSize).toBe("110%");
    updatePreferences({ density: "compact" });
    expect(saved(KEY)).toMatchObject({ theme: "sakura", scale: 110, hidePath: true, density: "compact" });
    expect(currentAccent(defaults)).toBe("pink");
  });

  test("another theme and an accent color are kept", async () => {
    stored.set(OLD_KEY, JSON.stringify({ theme: "aurora", accent: "auto" }));
    await start();
    expect(root.dataset).toMatchObject({ theme: "aurora", accent: "mint" });

    stored.set(OLD_KEY, JSON.stringify({ theme: "dusk", accent: "cyan" }));
    await start();
    expect(root.dataset).toMatchObject({ theme: "sakura", accent: "cyan" });
  });

  test("Crépuscule stays once chosen again", async () => {
    stored.set(OLD_KEY, JSON.stringify({ theme: "dusk" }));
    const { updatePreferences } = await start();

    updatePreferences({ theme: "dusk" });
    await start();

    expect(root.dataset).toMatchObject({ theme: "dusk", accent: "violet" });
  });

  test("an unreadable record gives the defaults", async () => {
    stored.set(OLD_KEY, "{");

    await start();

    expect(root.dataset).toMatchObject({ theme: "sakura", accent: "pink" });
  });
});
