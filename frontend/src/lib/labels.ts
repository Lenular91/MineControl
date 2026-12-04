import type { components } from "@/api/schema";

type Schemas = components["schemas"];

export const SOFTWARE_LABELS: Record<Schemas["ServerSoftware"], string> = {
  vanilla: "Vanilla",
  paper: "Paper",
};

export const GAMEMODE_LABELS: Record<Schemas["GameMode"], string> = {
  survival: "Survie",
  creative: "Créatif",
  adventure: "Aventure",
  spectator: "Spectateur",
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
