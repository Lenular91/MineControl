import type { PluginCategory, PluginItem, PluginSort, PluginSource, PluginVersion } from "@/api/queries";
import { PLUGINS, type Addon } from "@/features/servers/plugins/addons";

export const SOURCE_LABELS: Record<PluginSource, string> = {
  modrinth: "Modrinth",
  hangar: "Hangar",
};

/** MineControl's categories, each mapped to the tags of both sources (ADR 0020). */
export const CATEGORY_LABELS: Record<PluginCategory, string> = {
  admin: "Administration",
  protection: "Protection",
  social: "Chat et social",
  economy: "Économie",
  gameplay: "Gameplay",
  minigames: "Mini-jeux",
  world: "Monde",
  optimization: "Optimisation",
  utility: "Utilitaires",
  library: "Bibliothèques",
};

export const SORT_LABELS: Record<PluginSort, string> = {
  relevance: "Pertinence",
  downloads: "Plus téléchargés",
  updated: "Mis à jour récemment",
  newest: "Nouveautés",
};

export const CHANNEL_LABELS: Record<PluginVersion["channel"], string> = {
  release: "Stable",
  beta: "Bêta",
  alpha: "Alpha",
};

/** What the user should know about an installed plugin or mod, most serious first. */
export function pluginWarnings(plugin: PluginItem, addon: Addon = PLUGINS): string[] {
  const warnings: string[] = [];
  if (plugin.problem) warnings.push(addon.problems[plugin.problem]);
  if (plugin.client_only) {
    warnings.push("Ce mod ne tourne que dans le jeu des joueurs : le serveur ne le charge pas.");
  }
  if (plugin.duplicate) {
    warnings.push(
      `Un autre fichier actif contient le même ${addon.noun} : ${addon.softwareLabel} n'en chargera qu'un.`,
    );
  }
  if (plugin.missing_dependencies.length > 0) {
    warnings.push(`Demande ${plugin.missing_dependencies.join(", ")}, absent ou désactivé.`);
  }
  return warnings;
}

/** "1 234 567" downloads, compact: "1,2 M". */
export function formatDownloads(count: number): string {
  return count.toLocaleString("fr-FR", { notation: "compact", maximumFractionDigits: 1 });
}

export function projectKey(source: PluginSource, projectId: string): string {
  return `${source}:${projectId}`;
}
