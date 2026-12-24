import { describe, expect, it } from "vitest";

import { byCategory } from "./categories";

const game = (name: string, category: string) => ({ name, category });

describe("byCategory", () => {
  it("keeps the order of the server, for the categories and inside them", () => {
    const groups = byCategory([game("BedWars", "PvP"), game("Rush", "PvP"), game("Jump", "Parcours")]);
    expect(groups.map(({ name, games }) => [name, games.map((item) => item.name)])).toEqual([
      ["PvP", ["BedWars", "Rush"]],
      ["Parcours", ["Jump"]],
    ]);
  });

  it("names a category once, even when its games are apart", () => {
    const groups = byCategory([game("BedWars", "PvP"), game("Jump", "Parcours"), game("Rush", "PvP")]);
    expect(groups.map(({ name, games }) => [name, games.length])).toEqual([["PvP", 2], ["Parcours", 1]]);
  });

  it("has nothing to show without a game", () => {
    expect(byCategory([])).toEqual([]);
  });
});
