import {
  Archive,
  FolderOpen,
  LineChart,
  Puzzle,
  SlidersHorizontal,
  SquareTerminal,
  Users,
  type LucideIcon,
} from "lucide-react";

/** The server page's sections; the open one is kept in the address (?onglet=…). */
export const TAB_PARAM = "onglet";

export const TABS = [
  { id: "console", label: "Console", icon: SquareTerminal },
  { id: "joueurs", label: "Joueurs", icon: Users },
  { id: "sauvegardes", label: "Sauvegardes", icon: Archive },
  { id: "reglages", label: "Réglages", icon: SlidersHorizontal },
  { id: "plugins", label: "Plugins", icon: Puzzle },
  { id: "fichiers", label: "Fichiers", icon: FolderOpen },
  { id: "graphiques", label: "Graphiques", icon: LineChart },
] as const satisfies readonly { id: string; label: string; icon: LucideIcon }[];

export type TabId = (typeof TABS)[number]["id"];

export function isTab(value: string | null): value is TabId {
  return TABS.some((tab) => tab.id === value);
}

/** The address of a section of the current server page. */
export function tabSearch(tab: TabId): string {
  return tab === "console" ? "" : `?${TAB_PARAM}=${tab}`;
}
