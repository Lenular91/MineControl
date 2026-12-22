/** Before Minecraft 1.13: old block names and shorter scoreboard lines. */
export function oldNames(version: string): boolean {
  const [major = 0, minor = 0] = version.split(".").map((part) => Number.parseInt(part, 10) || 0);
  return major === 1 && minor < 13;
}

/** Blocks to suggest for a base wall. Minecraft 1.13 renamed them and dropped the « name:14 » variants. */
export function wallBlocks(version: string): string[] {
  return oldNames(version)
    ? ["cobblestone", "smooth_brick", "brick", "wood", "obsidian", "stained_clay:14", "stained_clay:11"]
    : ["cobblestone", "stone_bricks", "bricks", "oak_planks", "obsidian", "red_terracotta", "blue_terracotta"];
}
