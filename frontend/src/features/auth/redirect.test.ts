import { describe, expect, it } from "vitest";
import { redirectTarget } from "./redirect";

describe("redirectTarget", () => {
  it("accetta solo percorsi interni", () => {
    expect(redirectTarget({ from: "/trips/1?tab=spese" })).toBe("/trips/1?tab=spese");
    expect(redirectTarget({ from: "/invites/abc" })).toBe("/invites/abc");
    expect(redirectTarget({ from: "//evil.example" })).toBe("/trips");
    expect(redirectTarget({ from: "/\\evil.example" })).toBe("/trips");
    expect(redirectTarget({ from: "https://evil.example" })).toBe("/trips");
    expect(redirectTarget(null)).toBe("/trips");
  });
});
