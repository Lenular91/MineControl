import { describe, expect, it } from "vitest";
import { supportsHanami } from "../create/fkFormat";
import { isHanami, lockName } from "./fkHanami";

describe("places for lock chests", () => {
  it("names a lock chest without accents or spaces", () => {
    expect(lockName("Crypte des racines")).toBe("CrypteDesRacines");
    expect(lockName("Sous : Château en ruine")).toBe("SousChateauEnRuine");
    expect(lockName("Île de lave (Momiji)")).toBe("IleDeLaveMomiji");
    expect(lockName("Réserve du grand hameau des Lilas du Nord")).toHaveLength(32);
  });

  it("recognises the worlds of the shipped map", () => {
    expect(isHanami("FK_hanami_0011aabb")).toBe(true);
    expect(isHanami("world")).toBe(false);
  });

  it("offers the map to Minecraft 1.8 and to 1.20 or later", () => {
    expect(["1.8.8", "1.20", "1.21.4", "26.3"].map(supportsHanami)).toEqual([true, true, true, true]);
    expect(["1.7.10", "1.9", "1.12.2", "1.19.4"].map(supportsHanami)).toEqual([false, false, false, false]);
  });
});
