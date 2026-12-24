import type { components } from "@/api/schema";

type Schemas = components["schemas"];

export const SOFTWARE_LABELS: Record<Schemas["ServerSoftware"], string> = {
  vanilla: "Vanilla",
  paper: "Paper",
  fabric: "Fabric",
  neoforge: "NeoForge",
  forge: "Forge",
};

/** The software as the user knows it: a Fabric server made from Vanilla stays « Vanilla optimisé ». */
export function softwareLabel(server: { software: Schemas["ServerSoftware"]; vanilla_optimized: boolean }): string {
  return server.vanilla_optimized ? "Vanilla optimisé" : SOFTWARE_LABELS[server.software];
}

/** Fallen Kingdom's three ways to fight (ADR 0042). */
export const FK_COMBAT_LABELS: Record<Schemas["FkCombat"], string> = {
  modern: "Récent",
  modern_old_combat: "Récent, combat 1.8",
  legacy: "Ancien (1.8.8)",
};

export const GAMEMODE_LABELS: Record<Schemas["GameMode"], string> = {
  survival: "Survie",
  creative: "Créatif",
  adventure: "Aventure",
  spectator: "Spectateur",
};

export const JVM_PROFILE_LABELS: Record<Schemas["JvmProfile"], string> = {
  optimized: "Optimisées",
  standard: "Standard",
};

export const JVM_PROFILE_HINTS: Record<Schemas["JvmProfile"], string> = {
  optimized: "Ramasse-miettes G1 réglé pour Minecraft : moins de saccades dues à la mémoire.",
  standard: "Seulement la mémoire : Java choisit le reste.",
};

export const DIFFICULTY_LABELS: Record<Schemas["Difficulty"], string> = {
  peaceful: "Paisible",
  easy: "Facile",
  normal: "Normale",
  hard: "Difficile",
};

export const INSTALL_STATE_LABELS: Record<Schemas["InstallState"], string> = {
  pending: "Non installé",
  installing: "Installation…",
  installed: "Installé",
  failed: "Échec d'installation",
};

export const EVENT_LEVEL_LABELS: Record<Schemas["EventLevel"], string> = {
  info: "Information",
  warning: "Avertissement",
  error: "Erreur",
};

export const CHANNEL_LABELS: Record<Schemas["Channel"], string> = {
  release: "Release",
  snapshot: "Snapshot",
};

export const PAPER_AVAILABILITY_LABELS: Record<Schemas["PaperAvailability"], string> = {
  available: "Disponible",
  experimental_only: "Builds expérimentaux uniquement",
  unavailable: "Indisponible pour cette version",
  unknown: "Inconnue (Paper injoignable)",
};

export const PAPER_SUPPORT_LABELS: Record<Schemas["PaperSupport"], string> = {
  supported: "Supportée par Paper",
  unsupported: "Plus supportée par Paper",
};

export const VERSION_WARNINGS: Record<Schemas["VersionWarning"], { title: string; text: string }> = {
  log4shell: {
    title: "Vulnérable à Log4Shell",
    text: "Cette version embarque une bibliothèque Log4j vulnérable : elle exige les protections recommandées par Mojang. Préférez une version récente.",
  },
  historical: {
    title: "Version historique",
    text: "Version antérieure à la 1.8 : plus maintenue, protocole réseau ancien.",
  },
  snapshot: {
    title: "Version de développement",
    text: "Les snapshots peuvent être instables et corrompre un monde : faites des sauvegardes.",
  },
};

export const INSTALL_PHASE_LABELS: Record<Schemas["InstallPhase"], string> = {
  queued: "En attente",
  downloading: "Téléchargement",
  verifying: "Vérification",
  extracting: "Extraction",
  backing_up: "Sauvegarde",
  running_installer: "Exécution de l'installateur officiel",
  preparing_world: "Préparation du monde",
  done: "Installé",
  failed: "Échec",
  cancelled: "Annulé",
};

export const PREGEN_STATE_LABELS: Record<Schemas["PregenState"], string> = {
  waiting: "En attente du lancement",
  running: "En cours",
  paused_players: "En pause (joueurs connectés)",
  paused_user: "En pause",
  done: "Terminée",
};

export const DETECTION_SOURCE_LABELS: Record<Schemas["DetectionSource"], string> = {
  java_home: "JAVA_HOME",
  path: "PATH",
  registry: "Registre Windows",
  program_files: "Dossier d'installation",
  system_packages: "Paquets Linux",
};

export const SERVER_STATUS_LABELS: Record<Schemas["ServerStatus"], string> = {
  stopped: "Arrêté",
  starting: "Démarrage…",
  running: "En cours d'exécution",
  stopping: "Arrêt…",
  orphaned: "Orphelin",
};
