import { expect, test } from "vitest";

import { wallBlocks } from "./fkWalls";

test("the wall blocks follow the names of the Minecraft version", () => {
  expect(wallBlocks("1.8.8")).toContain("smooth_brick");
  expect(wallBlocks("1.12.2")).toContain("stained_clay:14");
  for (const version of ["1.13", "1.21.1", "26.3"]) {
    expect(wallBlocks(version)).toContain("stone_bricks");
    expect(wallBlocks(version).join()).not.toContain(":");
  }
});
