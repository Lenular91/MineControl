import { describe, expect, test } from "vitest";

import type { ServerItem } from "@/api/queries";

import {
  DEFAULT_PORT,
  canOptimize,
  canPregen,
  fkBorderSide,
  formFromServer,
  freePort,
  initialForm,
  minigamesForm,
  joinNames,
  toRequest,
  toUpdate,
  validateSettings,
  type Context,
  type ServerForm,
} from "./form";

const SERVER = {
  id: "9".repeat(32),
  name: "Survie",
  software: "vanilla",
  minecraft_version: "26.3",
  memory_min_mb: 1024,
  memory_max_mb: 2048,
  port: DEFAULT_PORT,
  max_players: 20,
  gamemode: "survival",
  difficulty: "normal",
  motd: "§6Salut",
  jvm_profile: "optimized",
  eula_accepted_at: null,
} as ServerItem; // the form reads these fields only

const EMPTY: Context = { systemMemoryMb: 16384, servers: [] };
const USED: Context = { systemMemoryMb: 8192, servers: [SERVER] };

function form(changes: Partial<ServerForm> = {}): ServerForm {
  return { ...initialForm("26.3", EMPTY), name: "Créatif", ...changes };
}

describe("initialForm", () => {
  test("never accepts the EULA for the user", () => {
    expect(initialForm("26.3", EMPTY).acceptEula).toBe(false);
    expect(initialForm("26.3", EMPTY, true).acceptEula).toBe(false);
    expect(toRequest(form()).accept_eula).toBe(false);
  });

  test.each([
    [16384, 1024, 2048],
    [3000, 1024, 1024],
    [600, 512, 512],
  ])("%i MB of memory gives %i to %i MB", (systemMemoryMb, min, max) => {
    expect(initialForm("26.3", { systemMemoryMb, servers: [] })).toMatchObject({ memoryMinMb: min, memoryMaxMb: max });
  });

  test("a Fallen Kingdom server runs on Paper", () => {
    expect(initialForm("26.3", EMPTY, true)).toMatchObject({ software: "paper", fk: { combat: "modern" } });
  });

  test("a minigames server fixes everything about the game", () => {
    const start = minigamesForm("26.1.2", EMPTY);
    expect(start).toMatchObject({
      software: "paper", minecraftVersion: "26.1.2", gamemode: "adventure", difficulty: "peaceful", acceptEula: false,
    });
    expect(toRequest(start)).toMatchObject({ minigames: true, pregen: false, optimized: false });
    expect(toRequest(form()).minigames).toBe(false);
  });

  test("takes the first free port", () => {
    expect(freePort([])).toBe(DEFAULT_PORT);
    expect(freePort([SERVER, { ...SERVER, port: DEFAULT_PORT + 1 }, { ...SERVER, port: DEFAULT_PORT + 3 }])).toBe(
      DEFAULT_PORT + 2,
    );
  });
});

describe("validateSettings", () => {
  test("accepts the starting form once named", () => {
    expect(validateSettings(form(), EMPTY)).toEqual({});
  });

  test.each<[string, Partial<ServerForm>, string]>([
    ["a blank name", { name: "   " }, "name"],
    ["a name of 65 characters", { name: "a".repeat(65) }, "name"],
    ["another server's name in another case", { name: " SURVIE " }, "name"],
    ["another server's port", { port: DEFAULT_PORT }, "port"],
    ["a reserved port", { port: 1023 }, "port"],
    ["a port that does not exist", { port: 65536 }, "port"],
    ["an empty number field", { port: Number.NaN }, "port"],
    ["less than 512 MB", { memoryMinMb: 511 }, "memoryMinMb"],
    ["more memory than the machine", { memoryMaxMb: 8193 }, "memoryMaxMb"],
    ["a maximum under the minimum", { memoryMinMb: 2048, memoryMaxMb: 1024 }, "memoryMaxMb"],
    ["no player", { maxPlayers: 0 }, "maxPlayers"],
    ["half a player", { maxPlayers: 1.5 }, "maxPlayers"],
    ["a message of three lines", { motd: "a\nb\nc" }, "motd"],
    ["a message of 257 characters", { motd: "a".repeat(257) }, "motd"],
  ])("refuses %s", (_label, changes, field) => {
    const errors = validateSettings(form({ port: DEFAULT_PORT + 1, ...changes }), USED);
    expect(Object.keys(errors)).toEqual([field]);
  });

  test("accepts each limit itself", () => {
    const limits = { name: "a".repeat(64), port: 65535, maxPlayers: 1000, memoryMinMb: 512, memoryMaxMb: 8192 };
    expect(validateSettings(form({ ...limits, motd: "a".repeat(256) }), USED)).toEqual({});
  });
});

describe("toRequest", () => {
  test("sends the trimmed name and Minecraft's own codes", () => {
    expect(toRequest(form({ name: "  Créatif ", motd: "&6Salut & toi" }))).toMatchObject({
      name: "Créatif",
      motd: "§6Salut & toi",
    });
  });

  test("sends only the options the software has", () => {
    expect(toRequest(form({ software: "paper" }))).toMatchObject({ fabric_api: false, optimized: false, pregen: true });
    expect(toRequest(form({ software: "fabric" }))).toMatchObject({ fabric_api: true, optimized: true, pregen: true });
    expect(toRequest(form({ software: "vanilla", optimized: false }))).toMatchObject({ pregen: false });
    expect(toRequest(form({ software: "vanilla" }), false)).toMatchObject({ optimized: false, pregen: false });
  });

  test("a Fallen Kingdom server brings its own map: nothing to pre-generate", () => {
    const request = toRequest({ ...initialForm("26.3", EMPTY, true), name: "FK" });
    expect(request).toMatchObject({ software: "paper", pregen: false, fallen_kingdom: { combat: "modern" } });
    expect(toRequest(form())).not.toHaveProperty("fallen_kingdom");
  });
});

describe("toUpdate", () => {
  test("an unchanged server sends nothing, codes included", () => {
    expect(toUpdate(formFromServer(SERVER), SERVER)).toEqual({});
  });

  test("sends only what changed", () => {
    expect(toUpdate({ ...formFromServer(SERVER), port: 25570, motd: "&aSalut" }, SERVER)).toEqual({
      port: 25570,
      motd: "§aSalut",
    });
  });
});

describe("options", () => {
  test("optimising is never offered for Paper, and stays offered while Modrinth is unknown", () => {
    expect(canOptimize("paper", undefined)).toBe(false);
    expect(canOptimize("fabric", undefined)).toBe(true);
  });

  test("pre-generation needs more than plain Vanilla", () => {
    expect([canPregen("vanilla", false), canPregen("vanilla", true), canPregen("paper", false)]).toEqual([
      false,
      true,
      true,
    ]);
  });

  test("the Fallen Kingdom border grows with the players, between 500 and 2000", () => {
    expect([1, 2, 10, 17, 40].map(fkBorderSide)).toEqual([500, 500, 1300, 2000, 2000]);
  });

  test("names are joined in French", () => {
    expect([[], ["A"], ["A", "B"], ["A", "B", "C"]].map(joinNames)).toEqual(["", "A", "A et B", "A, B et C"]);
  });
});
