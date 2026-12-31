import type { Missing, Slowdown, Vitals, VitalsSample } from "@/api/queries";
import type { Tone } from "@/lib/tones";

const DECIMAL = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });

/** Why a measure is not there, in a few words. A missing measure is never shown as a zero. */
export const MISSING: Record<Missing, string> = {
  off: "Le diagnostic est coupé.",
  stopped: "Le serveur est arrêté.",
  starting: "Le serveur démarre.",
  software: "Seuls les serveurs Paper donnent cette mesure sans s’ouvrir au réseau.",
  version: "Cette version ne donne pas cette mesure.",
  next_start: "Disponible au prochain démarrage du serveur.",
  no_answer: "Le serveur n’a pas répondu à la dernière question.",
  paused: "Personne ne joue : le jeu est en pause.",
  java: "Java 8 ne donne pas cette mesure.",
  waiting: "Première mesure dans quelques secondes.",
};

export function formatNumber(value: number): string {
  return DECIMAL.format(value);
}

/** 47.9 → "47,9 ms"; 1240 → "1,2 s". */
export function formatMs(ms: number): string {
  return ms >= 1000 ? `${DECIMAL.format(ms / 1000)} s` : `${DECIMAL.format(ms)} ms`;
}

/** The time one tick may take: 50 ms at 20 ticks per second. */
export function tickBudget(targetTps: number | null): number {
  return 1000 / (targetTps ?? 20);
}

/** The last measure, unless it is known to say nothing now. */
export function currentSample(vitals: Vitals): VitalsSample | null {
  if (vitals.ticks_missing !== null) return null;
  return vitals.samples.at(-1) ?? null;
}

export interface Verdict {
  tone: Tone;
  title: string;
  text: string;
}

/** What the figures mean, for somebody who does not know what a tick is. */
export function verdict(vitals: Vitals): Verdict {
  const sample = currentSample(vitals);
  if (!sample || (sample.tps === null && sample.average_ms === null)) {
    const why = vitals.ticks_missing ?? "waiting";
    if (why === "paused") return { tone: "success", title: "Le serveur se repose", text: MISSING.paused };
    return { tone: "info", title: "Rythme inconnu pour l’instant", text: MISSING[why] };
  }
  if (vitals.tick_state === "frozen") {
    return { tone: "info", title: "Le temps du jeu est figé", text: "Quelqu’un a utilisé /tick freeze." };
  }
  if (vitals.tick_state === "sprinting") {
    return { tone: "info", title: "Le jeu est accéléré", text: "Quelqu’un a utilisé /tick sprint." };
  }
  const target = vitals.target_tps ?? 20;
  const budget = tickBudget(vitals.target_tps);
  if (sample.tps !== null && sample.tps < (vitals.settings.slow_tps * target) / 20) {
    return {
      tone: "danger",
      title: "Le serveur ralentit",
      text: `Le jeu avance de ${formatNumber(sample.tps)} pas par seconde au lieu de ${formatNumber(target)} : les joueurs le sentent.`,
    };
  }
  if (sample.p95_ms !== null && sample.p95_ms > budget) {
    return {
      tone: "warning",
      title: "Le serveur est à la limite",
      text: `Un pas sur vingt dépasse les ${formatMs(budget)} prévues : de petites saccades sont possibles.`,
    };
  }
  return {
    tone: "success",
    title: "Le serveur suit le rythme",
    text: "Le jeu avance à la bonne vitesse, sans saccade.",
  };
}

export interface Lane {
  /** What the whole width stands for, in milliseconds. */
  top: number;
  budget: number;
  /** Percentages of the width, or null when that figure is not known. */
  average: number | null;
  p95: number | null;
  p99: number | null;
}

/** Where the figures go on the line of the tick, whose budget is always visible. */
export function lane(sample: VitalsSample, targetTps: number | null): Lane {
  const budget = tickBudget(targetTps);
  const top = Math.max(budget * 1.25, ...[sample.average_ms, sample.p95_ms, sample.p99_ms].map((ms) => (ms ?? 0) * 1.05));
  const place = (ms: number | null) => (ms === null ? null : (ms / top) * 100);
  return {
    top,
    budget: (budget / top) * 100,
    average: place(sample.average_ms),
    p95: place(sample.p95_ms),
    p99: place(sample.p99_ms),
  };
}

/** How bad it was: only what was measured. */
export function slowdownFacts(slowdown: Slowdown): string[] {
  const facts: string[] = [];
  if (slowdown.lowest_tps !== null) facts.push(`${formatNumber(slowdown.lowest_tps)} TPS au plus bas`);
  if (slowdown.longest_tick_ms !== null) facts.push(`un pas de ${formatMs(slowdown.longest_tick_ms)}`);
  if (slowdown.gc_ms !== null && slowdown.gc_ms >= 50) {
    facts.push(`dont ${formatMs(slowdown.gc_ms)} de nettoyage de la mémoire`);
  }
  return facts;
}

/** What was going on. It says « pendant », never « à cause de »: nobody can tell. */
export function slowdownAround(slowdown: Slowdown): string {
  const during = [...slowdown.games];
  if (slowdown.backup) during.push("une sauvegarde");
  if (slowdown.pregeneration) during.push("la préparation du monde");
  const players =
    slowdown.players === null
      ? null
      : slowdown.players === 0
        ? "personne en ligne"
        : `${String(slowdown.players)} joueur${slowdown.players > 1 ? "s" : ""} en ligne`;
  const parts = [players, during.length > 0 ? `pendant : ${during.join(", ")}` : null];
  return parts.filter((part) => part !== null).join(" · ");
}

const WORLDS: Readonly<Record<string, string>> = {
  "minecraft:overworld": "Monde principal",
  "minecraft:the_nether": "Nether",
  "minecraft:the_end": "End",
  "minijeux:arenes": "Arènes des mini-jeux",
};

export function worldName(world: string): string {
  return WORLDS[world] ?? world.replace(/^minecraft:/, "");
}
