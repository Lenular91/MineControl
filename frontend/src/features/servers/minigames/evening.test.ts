import { describe, expect, it } from "vitest";

import type { Evening, EveningGame } from "@/api/queries";

import { inLobby, points, roundRunning, sendBlocked } from "./evening";

function game(change: Partial<EveningGame> = {}): EveningGame {
  return { id: "spleef", name: "Spleef", category: "Élimination", min_players: 2, ready: true, phase: "waiting", players: [], watching: [], ...change };
}

function evening(change: Partial<Evening> = {}): Evening {
  return {
    games: [game()],
    online: ["Ana", "Bob"],
    standings: [],
    rounds: [],
    round_count: 0,
    started_at: null,
    update_available: false,
    founder: null,
    admins: [],
    titles_ready: true,
    known_players: [],
    ...change,
  };
}

describe("evening", () => {
  it("lets everyone be sent when nothing is in progress", () => {
    expect(sendBlocked(evening(), true)).toBeNull();
    expect(sendBlocked(evening({ games: [game({ phase: "countdown", players: ["Ana"] })] }), true)).toBeNull();
    expect(sendBlocked(evening({ online: null }), true)).toBeNull();
  });

  it("says what prevents it", () => {
    expect(sendBlocked(evening(), false)).toContain("Démarrez");
    expect(sendBlocked(evening({ games: [game({ ready: false })] }), true)).toContain("à jour");
    expect(sendBlocked(evening({ online: [] }), true)).toContain("Personne");
    expect(sendBlocked(evening({ games: [game({ phase: "playing", players: ["Ana"] })] }), true)).toContain("manche");
  });

  it("tells who is in the lobby", () => {
    const view = evening({ online: ["Ana", "Bob", "Cyd"], games: [game({ phase: "playing", players: ["Ana"], watching: ["Cyd"] })] });
    expect(inLobby(view)).toEqual(["Bob"]);
    expect(roundRunning(view)).toBe(true);
    expect(inLobby(evening({ online: null }))).toEqual([]);
  });

  it("writes points", () => {
    expect([points(0), points(1), points(3)]).toEqual(["0 point", "1 point", "3 points"]);
  });
});
