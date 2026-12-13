import { describe, expect, it } from "vitest";
import { formatDateRange, parseIsoDate } from "./date";

describe("date", () => {
  it("legge le date ISO come date locali", () => {
    const date = parseIsoDate("2026-08-10");
    expect([date.getFullYear(), date.getMonth(), date.getDate()]).toEqual([2026, 7, 10]);
  });

  it("descrive l'intervallo del viaggio", () => {
    expect(formatDateRange("2026-08-10", "2026-08-17")).toMatch(/^10\s?–\s?17 ago 2026$/);
    expect(formatDateRange("2026-08-10", null)).toBe("dal 10 ago 2026");
    expect(formatDateRange(null, "2026-08-17")).toBe("fino al 17 ago 2026");
    expect(formatDateRange(null, null)).toBe("Date da definire");
  });
});
