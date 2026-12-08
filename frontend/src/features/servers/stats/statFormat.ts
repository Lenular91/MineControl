import { Compass, Gem, Pickaxe, Skull, Swords, Timer, type LucideIcon } from "lucide-react";

import type { RecordKind, StatUnit, StatsPeriod } from "@/api/queries";

const LOCALE = "fr-FR";
const TICKS_PER_SECOND = 20;

/** 20 ticks a second: 72000 → "1 h 00"; 1200 → "1 min". */
export function formatTicks(ticks: number): string {
  const minutes = Math.floor(ticks / TICKS_PER_SECOND / 60);
  const hours = Math.floor(minutes / 60);
  if (hours > 0) return `${hours.toLocaleString(LOCALE)} h ${String(minutes % 60).padStart(2, "0")}`;
  return `${String(minutes)} min`;
}

/** Centimetres: 31200 → "312 m"; 312000 → "3,1 km". */
export function formatDistance(cm: number): string {
  const metres = cm / 100;
  if (metres >= 1000) return `${(metres / 1000).toLocaleString(LOCALE, { maximumFractionDigits: 1 })} km`;
  return `${Math.round(metres).toLocaleString(LOCALE)} m`;
}

export function formatCount(value: number): string {
  return value.toLocaleString(LOCALE);
}

export function formatValue(value: number, unit: StatUnit): string {
  if (unit === "ticks") return formatTicks(value);
  if (unit === "cm") return formatDistance(value);
  return formatCount(value);
}

export const CATEGORY_TITLES: Record<string, string> = {
  "minecraft:mined": "Blocs minés",
  "minecraft:crafted": "Objets fabriqués",
  "minecraft:used": "Objets utilisés",
  "minecraft:broken": "Objets cassés",
  "minecraft:picked_up": "Objets ramassés",
  "minecraft:dropped": "Objets jetés",
  "minecraft:killed": "Mobs tués",
  "minecraft:killed_by": "Tué par",
  "minecraft:custom": "Divers",
};

export const RECORDS: Record<RecordKind, { title: string; icon: LucideIcon; format: (value: number) => string }> = {
  play_time: { title: "Le plus présent", icon: Timer, format: formatTicks },
  deaths: { title: "Le plus de morts", icon: Skull, format: formatCount },
  blocks_mined: { title: "Le mineur", icon: Pickaxe, format: (value) => `${formatCount(value)} blocs` },
  mobs_killed: { title: "Le chasseur", icon: Swords, format: (value) => `${formatCount(value)} mobs` },
  distance: { title: "L'explorateur", icon: Compass, format: formatDistance },
  diamonds: { title: "Diamants minés", icon: Gem, format: formatCount },
};

/** The period in the address (?periode=…), in French. */
export const PERIODS: { id: StatsPeriod; param: string; label: string }[] = [
  { id: "total", param: "total", label: "Total" },
  { id: "month", param: "mois", label: "Ce mois-ci" },
  { id: "week", param: "semaine", label: "Cette semaine" },
];
