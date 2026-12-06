import type { AddonKind, PluginCategory, PluginItem, PluginSource, ServerItem } from "@/api/queries";

/** What differs between a Paper server's plugins and a Fabric server's mods (ADR 0024). */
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

export const MODS: Addon = {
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

/** The section a server shows: mods on Fabric, plugins otherwise. */
export function addonFor(server: Pick<ServerItem, "software">): Addon {
  return server.software === "fabric" ? MODS : PLUGINS;
}
