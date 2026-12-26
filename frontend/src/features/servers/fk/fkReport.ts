import type { FkReport, FkReports, FkTeamScore } from "@/api/queries";

// Same limit as the announcement in the chat (services/fk_scores.py).
const TIED_NAMES = 3;

/** « 0 kill », « 1 mort », « 5 kills ». */
export function counted(count: number, word: string): string {
  return `${String(count)} ${word}${count > 1 ? "s" : ""}`;
}

export function tally(team: FkTeamScore): { kills: number; deaths: number } {
  return {
    kills: team.players.reduce((sum, player) => sum + player.kills, 0),
    deaths: team.players.reduce((sum, player) => sum + player.deaths, 0),
  };
}

/** The winner, then the teams whose room still stands, then the most kills; the best players first. */
export function ranked(teams: readonly FkTeamScore[], winner: string | null): FkTeamScore[] {
  const place = (team: FkTeamScore) => (team.name === winner ? 0 : team.captured ? 2 : 1);
  return teams
    .map((team) => ({
      ...team,
      players: [...team.players].sort(
        (a, b) => b.kills - a.kills || a.deaths - b.deaths || a.name.localeCompare(b.name),
      ),
    }))
    .sort((a, b) => place(a) - place(b) || tally(b).kills - tally(a).kills);
}

/** « Meilleur tueur : Ana (5 kills) », as the chat says it; null without any kill. */
export function bestKillers(teams: readonly FkTeamScore[]): string | null {
  const players = teams.flatMap((team) => team.players);
  const best = Math.max(0, ...players.map((player) => player.kills));
  if (best === 0) return null;
  const names = players.filter((player) => player.kills === best).map((player) => player.name);
  const count = counted(best, "kill");
  if (names.length === 1) return `Meilleur tueur : ${names.join("")} (${count})`;
  const who = names.length > TIED_NAMES
    ? `${String(names.length)} joueurs à égalité`
    : `${names.slice(0, -1).join(", ")} et ${names.slice(-1).join("")}`;
  return `Meilleurs tueurs : ${who} (${count})`;
}

export function outcome(report: FkReport): string {
  return report.winner === null ? "Gagnant non indiqué" : `Victoire de l’équipe ${report.winner}`;
}

/** A game the plugin has not saved: nothing told which chest rooms were captured. */
export function roomsUnknown(teams: readonly FkTeamScore[]): boolean {
  return teams.some((team) => team.captured === null);
}

/** The scores of a game its server was stopped during are dated from the plugin's save. */
export function isKept({ current, reports }: FkReports): boolean {
  const saved = current?.saved_at ?? null;
  return saved !== null && reports.some((report) => Date.parse(report.ended_at) === Date.parse(saved));
}
