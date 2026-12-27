import { describe, expect, it } from "vitest";

import { titlesProblem, withAdmin } from "./titles";

describe("titles", () => {
  it("adds an admin once, whatever the case", () => {
    expect(withAdmin({ founder: "Ana", admins: ["Bob"] }, "Cyd")).toEqual({ founder: "Ana", admins: ["Bob", "Cyd"] });
    expect(withAdmin({ founder: "Ana", admins: ["Bob"] }, "bob")).toBeNull();
    expect(withAdmin({ founder: "Ana", admins: ["Bob"] }, "ANA")).toBeNull();
  });

  it("refuses what is not a player name, and an eleventh admin", () => {
    expect(withAdmin({ founder: null, admins: [] }, "")).toBeNull();
    expect(withAdmin({ founder: null, admins: [] }, "a b c")).toBeNull();
    const ten = Array.from({ length: 10 }, (_, index) => `Admin${String(index)}`);
    expect(withAdmin({ founder: null, admins: ten }, "Cyd")).toBeNull();
  });

  it("says what keeps the titles from being saved", () => {
    expect(titlesProblem({ founder: null, admins: [] })).toBeNull();
    expect(titlesProblem({ founder: "Ana", admins: ["Bob"] })).toBeNull();
    expect(titlesProblem({ founder: "A", admins: [] })).toContain("3 à 16");
    expect(titlesProblem({ founder: "bob", admins: ["Bob"] })).toContain("un seul titre");
  });
});
