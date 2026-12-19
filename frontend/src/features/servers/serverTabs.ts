import {
  Archive,
  Blocks,
  Castle,
  FolderOpen,
  LineChart,
  Map,
  Package,
  Puzzle,
  SlidersHorizontal,
  SquareTerminal,
  Trophy,
  Users,
  type LucideIcon,
} from "lucide-react";

/** The server page's sections; the open one is kept in the address (?onglet=…). */
export const TAB_PARAM = "onglet";

export const TABS = [
  { id: "console", label: "Console", icon: SquareTerminal },
  { id: "fk", label: "Fallen Kingdom", icon: Castle },
  { id: "joueurs", label: "Joueurs", icon: Users },
  { id: "statistiques", label: "Statistiques", icon: Trophy },
  { id: "mondes", label: "Mondes", icon: Map },
  { id: "sauvegardes", label: "Sauvegardes", icon: Archive },
  { id: "reglages", label: "Réglages", icon: SlidersHorizontal },
  { id: "plugins", label: "Plugins", icon: Puzzle },
  { id: "mods", label: "Mods", icon: Blocks },
  { id: "datapacks", label: "Datapacks", icon: Package },
  { id: "fichiers", label: "Fichiers", icon: FolderOpen },
  { id: "graphiques", label: "Graphiques", icon: LineChart },
] as const satisfies readonly { id: string; label: string; icon: LucideIcon }[];

export type TabId = (typeof TABS)[number]["id"];

const MOD_LOADERS: ReadonlySet<string> = new Set(["fabric", "neoforge", "forge"]);

/** A server with a mod loader has mods instead of plugins; the others never show mods.
 * Only a Fallen Kingdom server has the game master's tab. */
export function tabsFor(software: string, fallenKingdom = false): readonly (typeof TABS)[number][] {
  const hidden: TabId = MOD_LOADERS.has(software) ? "plugins" : "mods";
  return TABS.filter((tab) => tab.id !== hidden && (fallenKingdom || tab.id !== "fk"));
}

export function isTab(value: string | null, software?: string, fallenKingdom = false): value is TabId {
  const tabs = software === undefined ? TABS : tabsFor(software, fallenKingdom);
  return tabs.some((tab) => tab.id === value);
}

/** The address of a section of the current server page. */
export function tabSearch(tab: TabId): string {
  return tab === "console" ? "" : `?${TAB_PARAM}=${tab}`;
}
