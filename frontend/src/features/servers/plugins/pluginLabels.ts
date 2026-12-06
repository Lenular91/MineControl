import type { PluginCategory, PluginItem, PluginSort, PluginSource, PluginVersion } from "@/api/queries";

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

const PROBLEM_LABELS: Record<NonNullable<PluginItem["problem"]>, string> = {
  invalid_jar: "Ce fichier n'est pas une archive .jar valide.",
  no_descriptor: "Pas de plugin.yml : c'est peut-être une bibliothèque, ou un mod plutôt qu'un plugin.",
  invalid_descriptor: "Son plugin.yml est illisible.",
  other_loader: "Ce fichier est fait pour Forge, NeoForge ou Quilt : il ne sera pas chargé.",
};

/** What the user should know about an installed plugin, most serious first. */
export function pluginWarnings(plugin: PluginItem): string[] {
  const warnings: string[] = [];
  if (plugin.problem) warnings.push(PROBLEM_LABELS[plugin.problem]);
  if (plugin.duplicate) warnings.push("Un autre fichier actif contient le même plugin : Paper n'en chargera qu'un.");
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
