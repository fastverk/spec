import { describe, expect, it } from "vitest";

import { suggestionsFromTerms } from "../lib/grounding-suggestions";

describe("suggestionsFromTerms", () => {
  it("deduplicates locators and names every term already using them", () => {
    expect(suggestionsFromTerms([
      { project: "lending", surface: "admin", bound_to: "memberships.role = 'admin'" },
      { project: "lending", surface: "org admins", bound_to: "memberships.role = 'admin'" },
    ], "lending")).toEqual([
      {
        locator: "memberships.role = 'admin'",
        usedBy: ["admin", "org admins"],
        source: "existing",
      },
    ]);
  });

  it("keeps project bindings isolated and includes explicitly global bindings", () => {
    const rows = [
      { project: "lending", surface: "admin", bound_to: "lending.admin" },
      { project: "ampere", surface: "capacity", bound_to: "ampere.capacity" },
      { project: "", surface: "global", bound_to: "shared.locator" },
    ];

    expect(suggestionsFromTerms(rows, "lending").map((item) => item.locator)).toEqual([
      "lending.admin",
      "shared.locator",
    ]);
  });

  it("omits the term currently being edited and ignores empty bindings", () => {
    expect(suggestionsFromTerms([
      { project: "lending", surface: "admin", bound_to: "memberships.role" },
      { project: "lending", surface: "public", bound_to: "" },
    ], "lending", "admin")).toEqual([]);
  });
});
