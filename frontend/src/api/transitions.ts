import type { ServerItem } from "@/api/queries";
import type { Tone } from "@/lib/tones";

export interface Transition {
  title: string;
  description?: string;
  tone: Tone;
}

/**
 * What changed between two readings of the server list, worth telling: only
 * states the backend reported, one after the other. A server seen for the
 * first time says nothing.
 */
export function transitions(before: readonly ServerItem[], after: readonly ServerItem[]): Transition[] {
  const previous = new Map(before.map((server) => [server.id, server.status]));
  const found: Transition[] = [];
  for (const server of after) {
    const was = previous.get(server.id);
    if (was === undefined || was === server.status) continue;
    const name = `« ${server.name} »`;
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
