import { beforeEach, describe, expect, test, vi } from "vitest";

import type { ServerItem } from "@/api/queries";

const PREFIX = "minecontrol.library.v1.";
const BLANK = { favorite: false, category: "", cover: null, visited: 0 };
const PHOTO = "data:image/jpeg;base64,/9j/AAAA";

let stored: Map<string, string>;
let full: boolean;

/** The module reads the browser's storage when it loads: a new copy for each test. */
async function open(records: Record<string, unknown> = {}) {
  for (const [id, record] of Object.entries(records)) {
    stored.set(PREFIX + id, typeof record === "string" ? record : JSON.stringify(record));
  }
  return import("./library");
}

function saved(id: string): unknown {
  return JSON.parse(stored.get(PREFIX + id) ?? "null");
}

beforeEach(() => {
  vi.resetModules();
  stored = new Map();
  full = false;
  vi.stubGlobal("localStorage", {
    get length() {
      return stored.size;
    },
    key: (index: number) => [...stored.keys()][index] ?? null,
    getItem: (key: string) => stored.get(key) ?? null,
    setItem: (key: string, value: string) => {
      if (full) throw new Error("QuotaExceededError");
      stored.set(key, value);
    },
    removeItem: (key: string) => {
      stored.delete(key);
    },
  });
  vi.stubGlobal("window", {
    addEventListener: () => undefined,
    matchMedia: () => ({ matches: false }),
  });
});

describe("saved records", () => {
  test("a change keeps the rest of the record", async () => {
    const { editEntry } = await open({ a: { favorite: true, category: "Amis", cover: "sakura", visited: 5 } });
    expect(editEntry("a", { category: "Famille" })).toBe(true);
    expect(saved("a")).toEqual({ favorite: true, category: "Famille", cover: "sakura", visited: 5 });
  });

  test.each<[string, unknown]>([
    ["broken JSON", "{oops"],
    ["a list of nothing", "null"],
    ["wrong types", { favorite: "yes", category: 3, cover: 4, visited: "hier" }],
    ["a remote picture", { cover: "https://example.com/a.jpg" }],
    ["another picture format", { cover: "data:image/svg+xml;base64,AAAA" }],
    ["a picture that is too large", { cover: PHOTO + "A".repeat(240_000) }],
    ["an inherited property name", { cover: "toString" }],
    ["an impossible date", { visited: -1 }],
  ])("%s is read as an empty record", async (_label, record) => {
    const { editEntry } = await open({ a: record });
    editEntry("a", {});
    expect(saved("a")).toEqual(BLANK);
  });

  test("a local picture is kept and a long category is cut", async () => {
    const { CATEGORY_LIMIT, editEntry } = await open({ a: { cover: PHOTO, category: `  ${"x".repeat(50)}` } });
    editEntry("a", {});
    expect(saved("a")).toMatchObject({ cover: PHOTO, category: "x".repeat(CATEGORY_LIMIT) });
  });

  test("a full browser reports the failure and keeps the previous record", async () => {
    const { editEntry } = await open({ a: { ...BLANK, category: "Amis" } });
    full = true;
    expect(editEntry("a", { category: "Famille" })).toBe(false);
    expect(saved("a")).toMatchObject({ category: "Amis" });
  });
});

describe("clearing", () => {
  test("forgetting a server leaves the others", async () => {
    const { forgetServer } = await open({ a: BLANK, b: BLANK });
    forgetServer("a");
    expect([...stored.keys()]).toEqual([`${PREFIX}b`]);
  });

  test("clearing the library leaves the other settings", async () => {
    stored.set("minecontrol.appearance.v1", "{}");
    const { clearLibrary } = await open({ a: BLANK, b: BLANK });
    expect(clearLibrary()).toBe(true);
    expect([...stored.keys()]).toEqual(["minecontrol.appearance.v1"]);
  });
});

describe("display", () => {
  test("favourites and recent visits come first, unknown servers last", async () => {
    const { byFavorite, byRecent } = await open();
    const servers = ["new", "old", "recent"].map((id) => ({ id }) as ServerItem);
    const library = new Map([
      ["old", { ...BLANK, visited: 1, favorite: true }],
      ["recent", { ...BLANK, visited: 9 }],
    ]);
    expect(servers.toSorted(byRecent(library)).map((server) => server.id)).toEqual(["recent", "old", "new"]);
    expect(servers.toSorted(byFavorite(library)).map((server) => server.id)).toEqual(["old", "new", "recent"]);
  });

  test("a cover is the picture, the chosen theme or the current theme", async () => {
    const { coverSource } = await open();
    expect(coverSource(PHOTO as `data:image/jpeg;base64,${string}`, "dusk")).toBe(PHOTO);
    expect(coverSource("sakura", "dusk")).toBe("/themes/sakura.png");
    expect(coverSource(null, "dusk")).toBe("/themes/dusk.png");
  });
});
