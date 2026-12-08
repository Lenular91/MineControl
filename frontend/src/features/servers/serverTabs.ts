import {
  Archive,
  Blocks,
  FolderOpen,
  LineChart,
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
  { id: "joueurs", label: "Joueurs", icon: Users },
  { id: "statistiques", label: "Statistiques", icon: Trophy },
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

/** A server with a mod loader has mods instead of plugins; the others never show mods. */
export function tabsFor(software: string): readonly (typeof TABS)[number][] {
  const hidden: TabId = MOD_LOADERS.has(software) ? "plugins" : "mods";
  return TABS.filter((tab) => tab.id !== hidden);
}

export function isTab(value: string | null, software?: string): value is TabId {
  const tabs = software === undefined ? TABS : tabsFor(software);
  return tabs.some((tab) => tab.id === value);
}

/** The address of a section of the current server page. */
export function tabSearch(tab: TabId): string {
  return tab === "console" ? "" : `?${TAB_PARAM}=${tab}`;
}
