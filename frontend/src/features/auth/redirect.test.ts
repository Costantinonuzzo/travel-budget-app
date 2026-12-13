import { describe, expect, it } from "vitest";
import { redirectTarget } from "./redirect";

describe("redirectTarget", () => {
  it("accetta solo percorsi interni", () => {
    expect(redirectTarget({ from: "/trips/1?tab=spese" })).toBe("/trips/1?tab=spese");
    expect(redirectTarget({ from: "//evil.example" })).toBe("/");
    expect(redirectTarget({ from: "https://evil.example" })).toBe("/");
    expect(redirectTarget(null)).toBe("/");
  });
});
