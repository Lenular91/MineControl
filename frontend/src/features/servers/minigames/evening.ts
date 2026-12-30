import type { Evening, EveningGame } from "@/api/queries";

export const PHASE_LABELS: Record<EveningGame["phase"], string> = {
  waiting: "En attente",
  countdown: "Départ imminent",
  playing: "En cours",
  ended: "Terminé",
};

/** A round nobody may be taken out of without a confirmation. */
export function roundRunning(view: Evening): boolean {
  return view.games.some((game) => game.phase === "playing" || game.phase === "ended");
}

/** Connected players who are in no game. */
export function inLobby(view: Evening): string[] {
  const busy = new Set(view.games.flatMap((game) => [...game.players, ...game.watching]));
  return (view.online ?? []).filter((name) => !busy.has(name));
}

/** Why everyone cannot be sent to a game now; null when they can. */
export function sendBlocked(view: Evening, running: boolean): string | null {
  if (!running) return "Démarrez le serveur pour lancer un jeu.";
  if (view.games.some((game) => !game.ready)) {
    return "Mettez d’abord les mini-jeux à jour.";
  }
  if (view.online?.length === 0) return "Personne n’est connecté pour l’instant.";
  if (roundRunning(view)) return "Une manche est en cours : attendez sa fin ou rappelez tout le monde.";
  return null;
}

/** The time of a race, as the game writes it: 1:03.25. */
export function raceTime(seconds: number): string {
  const hundredths = Math.round(seconds * 100);
  const rest = (hundredths % 6000) / 100;
  return `${String(Math.floor(hundredths / 6000))}:${rest.toFixed(2).padStart(5, "0")}`;
}

export function points(count: number): string {
  return `${String(count)} point${count > 1 ? "s" : ""}`;
}
