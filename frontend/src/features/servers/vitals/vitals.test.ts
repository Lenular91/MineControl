import { describe, expect, it } from "vitest";

import type { Slowdown, Vitals, VitalsSample } from "@/api/queries";

import { currentSample, formatMs, lane, slowdownAround, slowdownFacts, verdict, worldName } from "./vitals";

function sample(change: Partial<VitalsSample> = {}): VitalsSample {
  return { at: "2026-12-31T12:00:00Z", tps: 20, average_ms: 4, p95_ms: 9, p99_ms: 21, longest_ms: 30, heap_used_bytes: null, ...change };
}

function vitals(change: Partial<Vitals> = {}): Vitals {
  return {
    server_id: "d",
    status: "running",
    settings: { level: "essential", interval_seconds: 10, slow_tps: 18, slow_tick_ms: 500 },
    ticks_missing: null,
    tick_state: "running",
    target_tps: 20,
    samples: [sample()],
    heap: null,
    heap_missing: "version",
    gc: null,
    gc_missing: "next_start",
    slowdowns: [],
    ...change,
  };
}

function slowdown(change: Partial<Slowdown> = {}): Slowdown {
  return {
    id: 1,
    started_at: "2026-12-31T12:00:00Z",
    ended_at: "2026-12-31T12:00:10Z",
    lowest_tps: 12.3,
    longest_tick_ms: 1240,
    gc_ms: 300,
    players: 3,
    games: ["Spleef"],
    backup: true,
    pregeneration: false,
    ...change,
  };
}

describe("the verdict", () => {
  it("says that all is well, that it is tight, or that it is slow", () => {
    expect(verdict(vitals()).tone).toBe("success");
    expect(verdict(vitals({ samples: [sample({ p95_ms: 62 })] })).title).toBe("Le serveur est à la limite");
    expect(verdict(vitals({ samples: [sample({ tps: 12.5 })] })).text).toContain("12,5 pas par seconde au lieu de 20");
  });

  it("follows the chosen threshold, and a rate that was lowered on purpose", () => {
    const settings = { ...vitals().settings, slow_tps: 19.5 };
    expect(verdict(vitals({ settings, samples: [sample({ tps: 19 })] })).tone).toBe("danger");
    expect(verdict(vitals({ target_tps: 10, samples: [sample({ tps: 10, p95_ms: 80 })] })).tone).toBe("success");
  });

  it("never judges what it does not know", () => {
    expect(verdict(vitals({ ticks_missing: "no_answer" })).title).toBe("Rythme inconnu pour l’instant");
    expect(verdict(vitals({ samples: [] })).text).toBe("Première mesure dans quelques secondes.");
    expect(verdict(vitals({ ticks_missing: "paused" })).tone).toBe("success");
    expect(verdict(vitals({ tick_state: "frozen", samples: [sample({ tps: 0 })] })).tone).toBe("info");
    expect(currentSample(vitals({ ticks_missing: "no_answer" }))).toBeNull(); // the old one is old
  });
});

describe("the line of the tick", () => {
  it("always shows the budget", () => {
    const calm = lane(sample(), 20);
    expect(calm.budget).toBeCloseTo(80);
    expect(calm.average).toBeCloseTo(6.4);
    const late = lane(sample({ p99_ms: 400 }), 20);
    expect(late.p99).toBeLessThan(100);
    expect(late.budget).toBeGreaterThan(10);
  });

  it("leaves out what is not known", () => {
    expect(lane(sample({ p95_ms: null }), 20).p95).toBeNull();
  });
});

describe("a slowdown", () => {
  it("tells what was measured and what was going on", () => {
    expect(slowdownFacts(slowdown())).toEqual([
      "12,3 TPS au plus bas",
      "un pas de 1,2 s",
      "dont 300 ms de nettoyage de la mémoire",
    ]);
    expect(slowdownAround(slowdown())).toBe("3 joueurs en ligne · pendant : Spleef, une sauvegarde");
  });

  it("invents nothing", () => {
    const unknown = slowdown({ lowest_tps: null, gc_ms: null, players: null, games: [], backup: false });
    expect(slowdownFacts(unknown)).toEqual(["un pas de 1,2 s"]);
    expect(slowdownAround(unknown)).toBe("");
    expect(slowdownAround({ ...unknown, players: 0 })).toBe("personne en ligne");
  });
});

it("writes times and worlds as people read them", () => {
  expect([formatMs(4.25), formatMs(999), formatMs(1240)]).toEqual(["4,3 ms", "999 ms", "1,2 s"]);
  expect(worldName("minijeux:arenes")).toBe("Arènes des mini-jeux");
  expect(worldName("minecraft:mine_world")).toBe("mine_world");
  expect(worldName("autre:monde")).toBe("autre:monde");
});
