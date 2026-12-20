import { lineup, rosterIssue } from "./fkFormat";
import type {
  Catalog,
  CatalogVersionDetail,
  JavaRequirement,
  PerformanceAvailability,
  ServerCreate,
  ServerItem,
  ServerUpdate,
} from "@/api/queries";
import type { components } from "@/api/schema";
import { filterVersions } from "@/features/catalog/filters";
import { MOTD_LINES, fromSection, toSection } from "@/lib/motd";

type Schemas = components["schemas"];
export type Software = Schemas["ServerSoftware"];
export type GameMode = Schemas["GameMode"];
export type Difficulty = Schemas["Difficulty"];
export type JvmProfile = Schemas["JvmProfile"];
export type FkCombat = Schemas["FkCombat"];

// Same limits as the backend (db/models.py, schemas/servers.py).
export const MIN_MEMORY_MB = 512;
export const MIN_PORT = 1024;
export const MAX_PORT = 65535;
export const DEFAULT_PORT = 25565;
export const MAX_PLAYERS = 1000;
export const MAX_NAME = 64;
export const MAX_MOTD = 256; // with Minecraft's codes (ADR 0040)
export const MEMORY_STEP_MB = 512;
export const EULA_URL = "https://aka.ms/MinecraftEULA";

// Fallen Kingdom (ADR 0042): same limits as the backend (services/fk_layout.py).
export const FK_MIN_PLAYERS = 2;
export const FK_MAX_PLAYERS = 40;
export const FK_DEFAULT_PLAYERS = 10;
export const FK_LEGACY_VERSION = "1.8.8";

/** The world border's side for the expected players, in blocks. */
export function fkBorderSide(players: number): number {
  return Math.max(500, Math.min(2000, 300 + 100 * players));
}

/** The newest release Paper publishes a stable build for: where a recent FK starts. */
export function newestPaperRelease(catalog: Catalog): string | undefined {
  return filterVersions(catalog.versions, { channel: "release", historical: false, paperOnly: true, search: "" })[0]
    ?.id;
}

/** A Fallen Kingdom server: how the players fight and how many are expected. */
export interface FkChoice {
  combat: FkCombat;
  expectedPlayers: number;
  count: number;
  map: string;
  roster: string;
  host: string;
  seats: number[];
}

export interface ServerForm {
  minecraftVersion: string;
  software: Software;
  name: string;
  memoryMinMb: number;
  memoryMaxMb: number;
  port: number;
  maxPlayers: number;
  gamemode: GameMode;
  difficulty: Difficulty;
  motd: string;
  jvmProfile: JvmProfile;
  acceptEula: boolean;
  /** Fabric only: install Fabric API with the server. */
  fabricApi: boolean;
  /** Performance mods and smoother settings (ADR 0038); not for Paper. */
  optimized: boolean;
  /** Chunky pre-generates the world around the spawn (ADR 0039); not for plain Vanilla. */
  pregen: boolean;
  /** A Fallen Kingdom server (Paper only); null for any other server. */
  fk: FkChoice | null;
}

export type SettingsField =
  | "name"
  | "memoryMinMb"
  | "memoryMaxMb"
  | "port"
  | "maxPlayers"
  | "expectedPlayers"
  | "motd";
export type SettingsErrors = Partial<Record<SettingsField, string>>;

/** What the settings are checked against: the machine and the other servers. */
export interface Context {
  systemMemoryMb: number;
  servers: readonly ServerItem[];
}

/** The first port from 25565 that no other server uses. */
export function freePort(servers: readonly ServerItem[]): number {
  const taken = new Set(servers.map((server) => server.port));
  let port = DEFAULT_PORT;
  while (taken.has(port) && port < MAX_PORT) port += 1;
  return port;
}

export function initialForm(version: string, context: Context, fallenKingdom = false): ServerForm {
  // 1–2 Go by default, less on a very small machine.
  const max = Math.max(MIN_MEMORY_MB, Math.min(2048, floorToStep(context.systemMemoryMb / 2)));
  const fk: FkChoice | null = fallenKingdom ? { combat: "modern", expectedPlayers: FK_DEFAULT_PLAYERS, count: 2, map: "", roster: "", host: "", seats: [] } : null;
  return {
    minecraftVersion: version,
    software: fk ? "paper" : "vanilla",
    name: "",
    memoryMinMb: Math.min(1024, max),
    memoryMaxMb: max,
    port: freePort(context.servers),
    maxPlayers: fk ? fk.expectedPlayers : 20,
    gamemode: "survival",
    difficulty: "normal",
    motd: fk ? "Fallen Kingdom" : "Un serveur Minecraft",
    jvmProfile: "optimized",
    acceptEula: false, // never accepted on the user's behalf
    fabricApi: true, // most Fabric mods need it
    optimized: true, // the players install nothing: every mod is optional for them
    pregen: true, // friends join a world that is already there
    fk,
  };
}

function floorToStep(megabytes: number): number {
  return Math.floor(megabytes / MEMORY_STEP_MB) * MEMORY_STEP_MB;
}

function between(value: number, low: number, high: number): boolean {
  return Number.isInteger(value) && value >= low && value <= high;
}

export function validateSettings(form: ServerForm, context: Context): SettingsErrors {
  const errors: SettingsErrors = {};
  const name = form.name.trim();
  if (name === "") errors.name = "Donnez un nom au serveur.";
  else if (name.length > MAX_NAME) errors.name = `${String(MAX_NAME)} caractères maximum.`;
  else if (
    context.servers.some(
      (server) => server.name.toLocaleLowerCase("fr-FR") === name.toLocaleLowerCase("fr-FR"),
    )
  ) {
    errors.name = "Un autre serveur porte déjà ce nom.";
  }

  if (!between(form.memoryMinMb, MIN_MEMORY_MB, context.systemMemoryMb)) {
    errors.memoryMinMb = `Entre ${String(MIN_MEMORY_MB)} et ${String(context.systemMemoryMb)} Mo.`;
  }
  if (!between(form.memoryMaxMb, MIN_MEMORY_MB, context.systemMemoryMb)) {
    errors.memoryMaxMb = `Entre ${String(MIN_MEMORY_MB)} et ${String(context.systemMemoryMb)} Mo (mémoire de la machine).`;
  } else if (!errors.memoryMinMb && form.memoryMaxMb < form.memoryMinMb) {
    errors.memoryMaxMb = "Le maximum doit être au moins égal au minimum.";
  }

  if (!between(form.port, MIN_PORT, MAX_PORT)) {
    errors.port = `Entre ${String(MIN_PORT)} et ${String(MAX_PORT)}.`;
  } else if (context.servers.some((server) => server.port === form.port)) {
    errors.port = "Un autre serveur utilise déjà ce port.";
  }

  if (form.fk) {
    if (!between(form.fk.expectedPlayers, FK_MIN_PLAYERS, FK_MAX_PLAYERS)) {
      errors.expectedPlayers = `Entre ${String(FK_MIN_PLAYERS)} et ${String(FK_MAX_PLAYERS)} joueurs.`;
    } else if (rosterIssue(form.fk)) errors.expectedPlayers = rosterIssue(form.fk);
  } else if (!between(form.maxPlayers, 1, MAX_PLAYERS)) {
    errors.maxPlayers = `Entre 1 et ${String(MAX_PLAYERS)}.`;
  }
  if (form.motd.split("\n").length > MOTD_LINES) errors.motd = "2 lignes maximum.";
  else if (toSection(form.motd).length > MAX_MOTD) errors.motd = `${String(MAX_MOTD)} caractères maximum, codes compris.`;
  return errors;
}

/** The Java the chosen software would run on; null when it is not available. */
export function javaFor(detail: CatalogVersionDetail, software: Software): JavaRequirement | null {
  return software === "paper" ? detail.paper_java : detail.java;
}

/** NeoForge's and Forge's installers run on the server's Java: it must be installed before the creation. */
export function javaNeededToInstall(software: Software): boolean {
  return software === "neoforge" || software === "forge";
}

/** Why this software cannot be installed for this version; null when it can. */
export function unavailableReason(detail: CatalogVersionDetail, software: Software): string | null {
  if (software === "vanilla") {
    return detail.vanilla.available ? null : "Mojang ne publie pas de serveur pour cette version.";
  }
  if (software === "fabric") {
    switch (detail.fabric.availability) {
      case "available":
        return null;
      case "unavailable":
        return "Fabric ne couvre pas cette version : choisissez Vanilla.";
      case "unknown":
        return "Fabric est injoignable pour le moment : choisissez Vanilla ou réessayez plus tard.";
    }
  }
  if (software === "neoforge") {
    switch (detail.neoforge.availability) {
      case "available":
        return null;
      case "beta_only":
        return "NeoForge n'a que des versions bêta pour cette version : choisissez Vanilla.";
      case "unavailable":
        return "NeoForge ne couvre pas cette version : choisissez Vanilla.";
      case "unknown":
        return "NeoForge est injoignable pour le moment : choisissez Vanilla ou réessayez plus tard.";
    }
  }
  if (software === "forge") {
    switch (detail.forge.availability) {
      case "available":
        return null;
      case "latest_only":
        return "Forge n'a pas encore de version recommandée pour cette version : choisissez Vanilla.";
      case "not_supported":
        return "MineControl installe Forge à partir de Minecraft 1.13 : choisissez Vanilla.";
      case "unavailable":
        return "Forge ne couvre pas cette version : choisissez Vanilla.";
      case "unknown":
        return "Forge est injoignable pour le moment : choisissez Vanilla ou réessayez plus tard.";
    }
  }
  switch (detail.paper.availability) {
    case "available":
      return null;
    case "experimental_only":
      return "Paper n'a que des builds expérimentaux pour cette version : choisissez Vanilla.";
    case "unavailable":
      return "Paper ne couvre pas cette version : choisissez Vanilla.";
    case "unknown":
      return "Paper est injoignable pour le moment : choisissez Vanilla ou réessayez plus tard.";
  }
}

/** The mods the catalogue says exist for the software and version. */
export function availableMods(availability: PerformanceAvailability | undefined): string[] {
  return availability?.mods.filter((mod) => mod.available).map((mod) => mod.name) ?? [];
}

/**
 * Whether « Serveur optimisé » applies: never for Paper; not when the catalogue
 * says there is nothing to install. Unknown (loading, Modrinth unreachable):
 * yes, the list is checked at install.
 */
export function canOptimize(software: Software, availability: PerformanceAvailability | undefined): boolean {
  if (software === "paper") return false;
  if (!availability?.reachable) return true;
  return availability.loader !== null && availableMods(availability).length > 0;
}

/** Pre-generation needs Chunky: a loader or Paper, so never plain Vanilla. */
export function canPregen(software: Software, optimized: boolean): boolean {
  return software !== "vanilla" || optimized;
}

/** « Lithium, FerriteCore et ModernFix ». */
export function joinNames(names: readonly string[]): string {
  if (names.length < 2) return names.join("");
  return `${names.slice(0, -1).join(", ")} et ${names[names.length - 1] ?? ""}`;
}

export function toRequest(form: ServerForm, optimizable = form.software !== "paper"): ServerCreate {
  return {
    name: form.name.trim(),
    software: form.software,
    minecraft_version: form.minecraftVersion,
    memory_min_mb: form.memoryMinMb,
    memory_max_mb: form.memoryMaxMb,
    port: form.port,
    max_players: form.fk ? form.fk.expectedPlayers + Number(Boolean(form.fk.host)) : form.maxPlayers,
    gamemode: form.gamemode,
    difficulty: form.difficulty,
    motd: toSection(form.motd),
    jvm_profile: form.jvmProfile,
    accept_eula: form.acceptEula,
    fabric_api: form.software === "fabric" && form.fabricApi,
    optimized: form.optimized && optimizable,
    pregen: !form.fk?.map && form.pregen && canPregen(form.software, form.optimized && optimizable),
    ...(form.fk ? { fallen_kingdom: {
      combat: form.fk.combat, expected_players: form.fk.expectedPlayers, groups: lineup(form.fk),
      map_id: form.fk.map, host: form.fk.host || null,
    } } : {}),
  };
}

/** An existing server's configuration, as the settings fields edit it. */
export function formFromServer(server: ServerItem): ServerForm {
  return {
    minecraftVersion: server.minecraft_version,
    software: server.software,
    name: server.name,
    memoryMinMb: server.memory_min_mb,
    memoryMaxMb: server.memory_max_mb,
    port: server.port,
    maxPlayers: server.max_players,
    gamemode: server.gamemode,
    difficulty: server.difficulty,
    motd: fromSection(server.motd), // edited with « & » codes
    jvmProfile: server.jvm_profile,
    acceptEula: server.eula_accepted_at !== null,
    fabricApi: false, // only offered at creation
    optimized: false, // only offered at creation
    pregen: false, // turned on from the server page
    fk: null, // only chosen at creation
  };
}

/** Only what differs from the server: the rest is left out of the request. */
export function toUpdate(form: ServerForm, server: ServerItem): ServerUpdate {
  const next: ServerUpdate = {
    name: form.name.trim(),
    memory_min_mb: form.memoryMinMb,
    memory_max_mb: form.memoryMaxMb,
    port: form.port,
    max_players: form.maxPlayers,
    gamemode: form.gamemode,
    difficulty: form.difficulty,
    motd: toSection(form.motd),
    jvm_profile: form.jvmProfile,
  };
  const current: Record<string, unknown> = { ...server };
  return Object.fromEntries(Object.entries(next).filter(([key, value]) => current[key] !== value));
}
