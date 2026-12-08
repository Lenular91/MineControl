import type { AddonKind, PluginCategory, PluginItem, PluginSource, ServerItem } from "@/api/queries";

/** What differs between a Paper server's plugins and a mod loader's mods (ADR 0024, 0026, 0027). */
export interface Addon {
  kind: AddonKind;
  software: ServerItem["software"];
  softwareLabel: string;
  title: string; // "Plugins"
  noun: string; // "plugin"
  plural: string; // "plugins"
  sources: PluginSource[];
  categories: PluginCategory[];
  description: string;
  folder: string;
  /** What deleting the jar leaves behind. */
  settingsKept: string;
  searchExample: string;
  problems: Record<NonNullable<PluginItem["problem"]>, string>;
}

const OTHER_LOADER = "Ce fichier est fait pour Forge, NeoForge ou Quilt : il ne sera pas chargé.";
const NOT_FOR_NEOFORGE = "Ce fichier est fait pour Fabric, Quilt ou Forge : NeoForge ne le chargera pas.";
const NOT_FOR_FORGE = "Ce fichier est fait pour NeoForge, Fabric ou Quilt : Forge ne le chargera pas.";

const ALL_CATEGORIES: PluginCategory[] = [
  "admin",
  "protection",
  "social",
  "economy",
  "gameplay",
  "minigames",
  "world",
  "optimization",
  "utility",
  "library",
];

export const PLUGINS: Addon = {
  kind: "plugins",
  software: "paper",
  softwareLabel: "Paper",
  title: "Plugins",
  noun: "plugin",
  plural: "plugins",
  sources: ["modrinth", "hangar"],
  categories: ALL_CATEGORIES,
  description: "Plugins Paper, depuis Modrinth et Hangar : vérifiés avant d'être installés.",
  folder: "plugins",
  settingsKept: "Son dossier de réglages reste dans plugins/.",
  searchExample: "Rechercher un plugin (ex. : hide and seek, permissions…)",
  problems: {
    invalid_jar: "Ce fichier n'est pas une archive .jar valide.",
    no_descriptor: "Pas de plugin.yml : c'est peut-être une bibliothèque, ou un mod plutôt qu'un plugin.",
    invalid_descriptor: "Son plugin.yml est illisible.",
    other_loader: OTHER_LOADER,
  },
};

export const FABRIC_MODS: Addon = {
  kind: "mods",
  software: "fabric",
  softwareLabel: "Fabric",
  title: "Mods",
  noun: "mod",
  plural: "mods",
  sources: ["modrinth"],
  // Modrinth has no protection category.
  categories: ALL_CATEGORIES.filter((category) => category !== "protection"),
  description:
    "Mods Fabric depuis Modrinth, vérifiés avant d'être installés. Ceux qui ne tournent que chez les joueurs ne sont pas proposés.",
  folder: "mods",
  settingsKept: "Ses réglages restent dans config/.",
  searchExample: "Rechercher un mod (ex. : lithium, voice chat…)",
  problems: {
    invalid_jar: "Ce fichier n'est pas une archive .jar valide.",
    no_descriptor: "Pas de fabric.mod.json : ce n'est pas un mod Fabric.",
    invalid_descriptor: "Son fabric.mod.json est illisible.",
    other_loader: OTHER_LOADER,
  },
};

export const NEOFORGE_MODS: Addon = {
  ...FABRIC_MODS,
  software: "neoforge",
  softwareLabel: "NeoForge",
  description:
    "Mods NeoForge depuis Modrinth, vérifiés avant d'être installés. Ceux qui ne tournent que chez les joueurs ne sont pas proposés.",
  searchExample: "Rechercher un mod (ex. : ferritecore, waystones…)",
  problems: {
    invalid_jar: "Ce fichier n'est pas une archive .jar valide.",
    no_descriptor: "Pas de neoforge.mods.toml : ce n'est pas un mod NeoForge.",
    invalid_descriptor: "Son neoforge.mods.toml est illisible.",
    other_loader: NOT_FOR_NEOFORGE,
  },
};

export const FORGE_MODS: Addon = {
  ...FABRIC_MODS,
  software: "forge",
  softwareLabel: "Forge",
  description:
    "Mods Forge depuis Modrinth, vérifiés avant d'être installés. Ceux qui ne tournent que chez les joueurs ne sont pas proposés.",
  searchExample: "Rechercher un mod (ex. : ferritecore, waystones…)",
  problems: {
    invalid_jar: "Ce fichier n'est pas une archive .jar valide.",
    no_descriptor: "Pas de mods.toml : ce n'est pas un mod Forge.",
    invalid_descriptor: "Son mods.toml est illisible.",
    other_loader: NOT_FOR_FORGE,
  },
};

/** Datapacks of any server from 1.13 (ADR 0034): only the catalogue is shared with plugins and mods. */
export const DATAPACKS: Addon = {
  ...FABRIC_MODS,
  kind: "datapacks",
  software: "vanilla",
  softwareLabel: "Minecraft",
  title: "Datapacks",
  noun: "datapack",
  plural: "datapacks",
  categories: ["gameplay", "world", "utility"],
  description:
    "Datapacks depuis Modrinth : ils changent les règles du jeu (recettes, mobs, objets…) sur tous les serveurs, vérifiés avant d'être installés.",
  folder: "world/datapacks",
  settingsKept: "",
  searchExample: "Rechercher un datapack (ex. : terralith, graves, more mob heads…)",
};

const MOD_ADDONS: Partial<Record<ServerItem["software"], Addon>> = {
  fabric: FABRIC_MODS,
  neoforge: NEOFORGE_MODS,
  forge: FORGE_MODS,
};

/** The section a server shows: mods with a mod loader, plugins otherwise. */
export function addonFor(server: Pick<ServerItem, "software">): Addon {
  return MOD_ADDONS[server.software] ?? PLUGINS;
}
