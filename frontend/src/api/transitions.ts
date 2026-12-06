import type { ServerItem } from "@/api/queries";
import type { Tone } from "@/lib/tones";

export interface Transition {
  title: string;
  description?: string;
  tone: Tone;
}

/** Whole seconds until ``at``, never below zero. */
function secondsUntil(at: string, now: number): number {
  return Math.max(0, Math.round((new Date(at).getTime() - now) / 1000));
}

/**
 * What changed between two readings of the server list, worth telling: only
 * states the backend reported, one after the other. A server seen for the
 * first time says nothing.
 */
export function transitions(
  before: readonly ServerItem[],
  after: readonly ServerItem[],
  now: number = Date.now(),
): Transition[] {
  const previous = new Map(before.map((server) => [server.id, server]));
  const found: Transition[] = [];
  for (const server of after) {
    const old = previous.get(server.id);
    if (old === undefined) continue;
    const was = old.status;
    const name = `« ${server.name} »`;
    const restart = server.crash_restart;
    // A crash MineControl will answer: told once per attempt, instead of "stopped".
    if (restart && restart.attempt !== old.crash_restart?.attempt) {
      found.push({
        title: `${name} a planté`,
        description: `Relance automatique dans ${String(secondsUntil(restart.at, now))} s (${String(restart.attempt)}/${String(restart.max_attempts)}).`,
        tone: "warning",
      });
      continue;
    }
    // Too many crashes: MineControl gave up (told once, even if seen a reading late).
    if (server.crash_restart_abandoned && !old.crash_restart_abandoned) {
      found.push({
        title: `${name} ne sera plus relancé`,
        description: "Il a planté 4 fois en 10 min : le diagnostic est sur la page du serveur.",
        tone: "danger",
      });
      continue;
    }
    if (was === server.status) continue;
    if (server.status === "running" && was === "starting") {
      found.push({ title: `${name} est prêt`, description: "Les joueurs peuvent se connecter.", tone: "success" });
    } else if (server.status === "stopped" && (was === "stopping" || was === "orphaned")) {
      found.push({ title: `${name} est arrêté`, description: "Le monde est sauvegardé.", tone: "success" });
    } else if (server.status === "stopped" && (was === "running" || was === "starting")) {
      found.push({
        title: `${name} s'est arrêté`,
        description: "Arrêt non demandé : le diagnostic est sur la page du serveur.",
        tone: "warning",
      });
    }
  }
  return found;
}
