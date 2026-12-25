/** Worlds installed from the map shipped with MineControl. */
export function isHanami(world: string) {
  return world.toLowerCase().startsWith("fk_hanami_");
}

/** The plugin accepts 32 letters, digits, dashes and underscores. */
export function lockName(place: string) {
  return place.normalize("NFD").replace(/\p{M}/gu, "").split(/[^a-zA-Z0-9]+/)
    .map(word => word.charAt(0).toUpperCase() + word.slice(1)).join("").slice(0, 32);
}
