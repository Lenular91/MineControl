import { describe, expect, it } from "vitest";

import type { FkReport, FkReports, FkTeamScore } from "@/api/queries";

import { bestKillers, counted, isKept, outcome, ranked, roomsUnknown, tally } from "./fkReport";

function team(name: string, players: [string, number, number][], captured: boolean | null = false): FkTeamScore {
  return {
    name,
    color: "#ff5555",
    captured,
    players: players.map(([player, kills, deaths]) => ({ name: player, kills, deaths })),
  };
}

function report(change: Partial<FkReport> = {}): FkReport {
  return { id: 1, ended_at: "2026-12-26T16:20:00Z", day: 4, winner: null, standing: null, teams: [], ...change };
}

const names = (teams: FkTeamScore[]) => teams.map((one) => one.name);

describe("the report of a Fallen Kingdom game", () => {
  it("reads the rooms still standing first, then the teams with the most kills", () => {
    const teams = [
      team("Rouge", [["Ana", 9, 0]], true),
      team("Bleu", [["Bob", 1, 0]]),
      team("Vert", [["Cyd", 2, 0], ["Dan", 2, 0]]),
      team("Jaune", [["Eve", 4, 0]]),
    ];
    expect(names(ranked(teams, null))).toEqual(["Vert", "Jaune", "Bleu", "Rouge"]);
  });

  it("puts the winner first, whatever the counters say", () => {
    const teams = [team("Rouge", [["Ana", 9, 0]]), team("Bleu", [["Bob", 0, 3]], true)];
    expect(names(ranked(teams, "Bleu"))).toEqual(["Bleu", "Rouge"]);
  });

  it("ranks players by kills, then by the fewest deaths, and leaves its input alone", () => {
    const teams = [team("Rouge", [["Zoe", 2, 3], ["Ana", 0, 0], ["Bob", 2, 1]])];
    expect(ranked(teams, null)[0]?.players.map((player) => player.name)).toEqual(["Bob", "Zoe", "Ana"]);
    expect(teams[0]?.players[0]?.name).toBe("Zoe");
  });

  it("adds up a team", () => {
    expect(tally(team("Rouge", [["Ana", 2, 1], ["Bob", 3, 4]]))).toEqual({ kills: 5, deaths: 5 });
  });

  it("names the best killers with the words of the chat", () => {
    expect(bestKillers([team("Rouge", [["Ana", 0, 2]])])).toBeNull();
    expect(bestKillers([team("Rouge", [["Ana", 1, 0]]), team("Bleu", [["Bob", 0, 1]])])).toBe("Meilleur tueur : Ana (1 kill)");
    const tied = [team("Rouge", [["Ana", 3, 0], ["Bob", 3, 0]]), team("Bleu", [["Cyd", 3, 0]])];
    expect(bestKillers(tied)).toBe("Meilleurs tueurs : Ana, Bob et Cyd (3 kills)");
    expect(bestKillers([...tied, team("Vert", [["Dan", 3, 0]])])).toBe("Meilleurs tueurs : 4 joueurs à égalité (3 kills)");
  });

  it("writes counts in French", () => {
    expect([counted(0, "kill"), counted(1, "mort"), counted(2, "mort")]).toEqual(["0 kill", "1 mort", "2 morts"]);
  });

  it("says who won, or that nobody was named", () => {
    expect(outcome(report({ winner: "Bleu" }))).toBe("Victoire de l’équipe Bleu");
    expect(outcome(report({ standing: "Bleu" }))).toBe("Gagnant non indiqué");
  });

  it("knows when the scores of an interrupted game are already kept", () => {
    const current = { saved_at: "2026-12-26T16:20:00.123456Z", day: 4, standing: null, teams: [] };
    const view = (change: Partial<FkReports>): FkReports => ({ current, reports: [], ...change });
    expect(isKept(view({}))).toBe(false);
    expect(isKept(view({ reports: [report({ ended_at: "2026-12-26T16:20:00.123456Z" })] }))).toBe(true);
    expect(isKept(view({ reports: [report({ ended_at: "2026-12-26T16:25:00Z" })] }))).toBe(false);
    expect(isKept(view({ current: null }))).toBe(false);
  });

  it("does not take the rooms of a game the plugin has not saved for standing ones", () => {
    const unsaved = [team("Rouge", [["Ana", 0, 1]], null), team("Bleu", [["Bob", 1, 0]], null)];
    expect(roomsUnknown(unsaved)).toBe(true);
    expect(roomsUnknown([team("Rouge", []), team("Bleu", [], true)])).toBe(false);
    expect(names(ranked(unsaved, null))).toEqual(["Bleu", "Rouge"]);
    const current = { saved_at: null, day: null, standing: null, teams: unsaved };
    expect(isKept({ current, reports: [report()] })).toBe(false);
  });
});
