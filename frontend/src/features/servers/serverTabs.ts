import {
  Activity,
  Archive,
  Blocks,
  Castle,
  FolderOpen,
  Map,
  Package,
  PartyPopper,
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
  { id: "soiree", label: "Soirée", icon: PartyPopper },
  { id: "joueurs", label: "Joueurs", icon: Users },
  { id: "statistiques", label: "Statistiques", icon: Trophy },
  { id: "mondes", label: "Mondes", icon: Map },
  { id: "sauvegardes", label: "Sauvegardes", icon: Archive },
  { id: "reglages", label: "Réglages", icon: SlidersHorizontal },
  { id: "plugins", label: "Plugins", icon: Puzzle },
  { id: "mods", label: "Mods", icon: Blocks },
  { id: "datapacks", label: "Datapacks", icon: Package },
  { id: "fichiers", label: "Fichiers", icon: FolderOpen },
  { id: "diagnostic", label: "Diagnostic", icon: Activity },
] as const satisfies readonly { id: string; label: string; icon: LucideIcon }[];

export type TabId = (typeof TABS)[number]["id"];

/** What the server was made for. */
export interface Purpose {
  fallenKingdom?: boolean;
  minigames?: boolean;
}

const MOD_LOADERS: ReadonlySet<string> = new Set(["fabric", "neoforge", "forge"]);

/** A server with a mod loader has mods instead of plugins; the others never show mods.
 * Only a Fallen Kingdom server has the game master's tab, only a minigames server the evening's. */
export function tabsFor(software: string, { fallenKingdom = false, minigames = false }: Purpose = {}): readonly (typeof TABS)[number][] {
  const hidden: TabId = MOD_LOADERS.has(software) ? "plugins" : "mods";
  return TABS.filter(
    (tab) => tab.id !== hidden && (fallenKingdom || tab.id !== "fk") && (minigames || tab.id !== "soiree"),
  );
}

export function isTab(value: string | null, software?: string, purpose: Purpose = {}): value is TabId {
  const tabs = software === undefined ? TABS : tabsFor(software, purpose);
  return tabs.some((tab) => tab.id === value);
}

/** Sections that were renamed: the addresses that people kept still open them. */
const RENAMED: Readonly<Record<string, TabId>> = { graphiques: "diagnostic" };

/** The section an address asks for, when this server has it. */
export function tabFrom(params: URLSearchParams, software: string, purpose: Purpose): TabId {
  const asked = params.get(TAB_PARAM);
  const tab = asked === null ? null : (RENAMED[asked] ?? asked);
  return isTab(tab, software, purpose) ? tab : "console";
}

/** The address of a section of the current server page. */
export function tabSearch(tab: TabId): string {
  return tab === "console" ? "" : `?${TAB_PARAM}=${tab}`;
}
