import { describe, expect, it } from "vitest";
import { tripItem } from "@/test/fixtures";
import { buildItinerary } from "./itinerary";
import { compareProposals, formatItemWhen } from "./items";
import { normalizeUrl } from "./schemas";

describe("normalizeUrl", () => {
  it("accetta http/https e aggiunge https:// se manca", () => {
    expect(normalizeUrl("https://www.booking.com/hotel")).toBe("https://www.booking.com/hotel");
    expect(normalizeUrl("booking.com/hotel")).toBe("https://booking.com/hotel");
    expect(normalizeUrl("  ")).toBeNull();
  });

  it("rifiuta schemi pericolosi o testo qualsiasi", () => {
    expect(normalizeUrl("javascript:alert(1)")).toBeNull();
    expect(normalizeUrl("data:text/html,ciao")).toBeNull();
    expect(normalizeUrl("ftp://example.com")).toBeNull();
    expect(normalizeUrl("non un link")).toBeNull();
  });
});

describe("compareProposals", () => {
  it("ordina per favorevoli meno contrari, poi favorevoli, poi anzianità", () => {
    const a = tripItem({ id: "a", votes: { approve: 3, neutral: 0, oppose: 2 }, created_at: "2026-12-01T00:00:00Z" });
    const b = tripItem({ id: "b", votes: { approve: 1, neutral: 0, oppose: 0 }, created_at: "2026-12-02T00:00:00Z" });
    const c = tripItem({ id: "c", votes: { approve: 2, neutral: 0, oppose: 0 }, created_at: "2026-12-03T00:00:00Z" });
    const d = tripItem({ id: "d", votes: { approve: 2, neutral: 0, oppose: 0 }, created_at: "2026-12-01T00:00:00Z" });
    expect([a, b, c, d].sort(compareProposals).map((i) => i.id)).toEqual(["d", "c", "a", "b"]);
  });
});

describe("formatItemWhen", () => {
  it("mostra l'orario della destinazione senza conversioni", () => {
    const sameDay = tripItem({ start_datetime: "2026-08-11T20:30:00Z", end_datetime: "2026-08-11T22:30:00Z" });
    const overnight = tripItem({ start_datetime: "2026-08-10T15:00:00Z", end_datetime: "2026-08-12T11:00:00Z" });
    expect(formatItemWhen(sameDay)).toMatch(/^mar 11 ago,? 20:30 – 22:30$/);
    expect(formatItemWhen(overnight)).toMatch(/^lun 10 ago,? 15:00 – mer 12 ago,? 11:00$/);
    expect(formatItemWhen(tripItem())).toBeNull();
  });
});

describe("buildItinerary", () => {
  it("numera i giorni dall'inizio del viaggio e separa le tappe speciali", () => {
    const items = [
      tripItem({ id: "late", status: "NEEDS_RESCHEDULE", start_datetime: "2026-08-20T10:00:00Z" }),
      tripItem({ id: "undated", status: "CONFIRMED" }),
      tripItem({ id: "proposal", start_datetime: "2026-08-10T10:00:00Z" }),
      tripItem({ id: "early", status: "CONFIRMED", start_datetime: "2026-08-09T23:00:00Z" }),
      tripItem({
        id: "car",
        status: "CONFIRMED",
        is_multi_day: true,
        start_datetime: "2026-08-10T09:00:00Z",
        end_datetime: "2026-08-11T18:00:00Z",
      }),
    ];

    const { days, undated, toReschedule } = buildItinerary(items, "2026-08-10");

    expect(days.map((d) => [d.day, d.dayNumber])).toEqual([
      ["2026-08-09", null], // prima dell'inizio: niente "Giorno 0"
      ["2026-08-10", 1],
      ["2026-08-11", 2],
    ]);
    expect(days[1]?.stays.map((i) => i.id)).toEqual(["car"]);
    expect(days[2]?.stays.map((i) => i.id)).toEqual(["car"]);
    expect(undated.map((i) => i.id)).toEqual(["undated"]);
    expect(toReschedule.map((i) => i.id)).toEqual(["late"]);
  });

  it("senza date del viaggio non numera i giorni", () => {
    const { days } = buildItinerary([tripItem({ status: "CONFIRMED", start_datetime: "2026-08-10T10:00:00Z" })], null);
    expect(days[0]?.dayNumber).toBeNull();
  });
});
