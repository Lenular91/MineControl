export const teamNames = ["Rouge", "Bleu", "Vert", "Jaune", "Violet", "Orange", "Cyan", "Rose", "Aqua", "Blanc"];

/** Shipped with MineControl; every other map comes from its author's site. */
export const hanami = { id: "hanami", name: "Hanami, les cinq jardins", author: "MineControl", bases: 5 };

const downloads = [
  { id: "oldschool", name: "Fallen Kingdoms Oldschool", author: "Endorah", bases: 2, theme: "Noël · 3 v 3 · Java 26.3", url: "https://endorah.net/fallen-kingdoms-oldschool/" },
  { id: "flying", name: "Flying Island", author: "patfrance", bases: 2, theme: "Îles flottantes", url: "https://forum.minecraft-france.fr/threads/map-fallen-kingdoms-flying-island-2-equipes.30489/" },
  { id: "fk8", name: "Fallen Kingdoms VIII", author: "Endorah", bases: 3, theme: "Village enneigé", url: "https://endorah.net/fallen-kingdoms-viii/" },
  { id: "angel", name: "Angel Kingdoms", author: "ChatMaleOooow", bases: 4, side: 768, theme: "Île centrale · Java 1.8 ou 1.21.10", url: "https://www.planetminecraft.com/project/map-fallen-kingdoms-4-quipes-768-x-768/" },
  { id: "gfight", name: "GFight Invitational", author: "Endorah", bases: 5, theme: "Temple maya", url: "https://endorah.net/fk-gfight-invitational/" },
  { id: "fk10", name: "Fallen Kingdoms X", author: "Endorah", bases: 10, theme: "Village de Namek", url: "https://endorah.net/fallen-kingdoms-x/" },
];

export const maps: (typeof hanami & { side?: number; theme?: string; url?: string })[] = [hanami, ...downloads];
/** The catalogue also offers these ones, under the shipped map. */
export const authorMaps = downloads;

/** The shipped map is drawn twice: for Minecraft 1.8, and for 1.20 or later. */
export function supportsHanami(version: string) {
  const [major = 0, minor = 0] = version.split(".").map(Number);
  return major > 1 || minor === 8 || minor >= 20;
}

export function supportsOldschool(version: string) {
  const [major = 0, minor = 0] = version.split(".").map(Number);
  return major > 26 || (major === 26 && minor >= 3);
}
