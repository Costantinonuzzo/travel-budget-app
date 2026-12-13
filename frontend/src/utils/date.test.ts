import { describe, expect, it } from "vitest";
import {
  addDays,
  daysBetween,
  formatDateRange,
  formatLongDay,
  formatWallClockTime,
  isoToWallClock,
  parseIsoDate,
  wallClockDay,
  wallClockToIso,
} from "./date";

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

describe("orari delle tappe (ora della destinazione)", () => {
  it("converte tra campo datetime-local e ISO senza spostare l'ora", () => {
    expect(wallClockToIso("2026-08-11T20:30")).toBe("2026-08-11T20:30:00Z");
    expect(wallClockToIso("")).toBeNull();
    expect(isoToWallClock("2026-08-11T20:30:00Z")).toBe("2026-08-11T20:30");
    expect(isoToWallClock("2026-08-11T22:30:00+02:00")).toBe("2026-08-11T20:30");
    expect(wallClockDay("2026-08-11T23:59:00Z")).toBe("2026-08-11");
    expect(formatWallClockTime("2026-08-11T07:05:00Z")).toBe("07:05");
  });

  it("conta i giorni anche a cavallo del cambio d'ora", () => {
    expect(addDays("2026-10-24", 2)).toBe("2026-10-26");
    expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
    expect(daysBetween("2026-03-28", "2026-03-30")).toBe(2);
    expect(formatLongDay("2026-08-11")).toBe("martedì 11 agosto");
  });
});
