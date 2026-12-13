/**
 * Le date del viaggio arrivano come "YYYY-MM-DD" (senza orario): vanno lette come date
 * locali, altrimenti new Date("2026-08-10") è mezzanotte UTC e in alcuni fusi diventa il 9.
 */
export function parseIsoDate(value: string): Date {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return new Date(Number.NaN);
  const [, year, month, day] = match.map(Number) as [number, number, number, number];
  return new Date(year, month - 1, day);
}

const dayFormat = new Intl.DateTimeFormat("it-IT", { day: "numeric", month: "short", year: "numeric" });
const dateTimeFormat = new Intl.DateTimeFormat("it-IT", {
  day: "numeric",
  month: "long",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

/** "10–17 ago 2026", "dal 10 ago 2026", "fino al 17 ago 2026" o "Date da definire". */
export function formatDateRange(start: string | null, end: string | null): string {
  if (start && end) return dayFormat.formatRange(parseIsoDate(start), parseIsoDate(end));
  if (start) return `dal ${dayFormat.format(parseIsoDate(start))}`;
  if (end) return `fino al ${dayFormat.format(parseIsoDate(end))}`;
  return "Date da definire";
}

/** Data e ora locali di un timestamp ISO 8601 (es. scadenza di un invito). */
export function formatDateTime(isoTimestamp: string): string {
  return dateTimeFormat.format(new Date(isoTimestamp));
}

/*
 * Orari delle tappe: sono l'ora "da orologio" della destinazione (le 20:30 a Lisbona),
 * salvata come UTC nominale. Si mostrano sempre senza conversioni di fuso, così chi
 * pianifica da un altro paese vede gli stessi orari di chi è già sul posto.
 */
const WALL_CLOCK = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/;

/** Valore di un campo datetime-local ("2026-07-11T20:30") -> ISO per l'API, o null se vuoto. */
export function wallClockToIso(local: string): string | null {
  return WALL_CLOCK.test(local) ? `${local}:00Z` : null;
}

/** ISO dall'API -> valore per un campo datetime-local. */
export function isoToWallClock(iso: string): string {
  return new Date(iso).toISOString().slice(0, 16);
}

/** Giorno del viaggio ("YYYY-MM-DD") in cui cade un orario di tappa. */
export function wallClockDay(iso: string): string {
  return new Date(iso).toISOString().slice(0, 10);
}

export function isWallClock(value: string): boolean {
  return WALL_CLOCK.test(value);
}

const timeFormat = new Intl.DateTimeFormat("it-IT", { hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
const shortDateTimeFormat = new Intl.DateTimeFormat("it-IT", {
  weekday: "short",
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "UTC",
});
const longDayFormat = new Intl.DateTimeFormat("it-IT", { weekday: "long", day: "numeric", month: "long" });

/** "20:30" */
export function formatWallClockTime(iso: string): string {
  return timeFormat.format(new Date(iso));
}

/** "sab 11 lug, 20:30" */
export function formatWallClock(iso: string): string {
  return shortDateTimeFormat.format(new Date(iso));
}

/** "sabato 11 luglio" per un giorno "YYYY-MM-DD". */
export function formatLongDay(day: string): string {
  return longDayFormat.format(parseIsoDate(day));
}

function toIsoDay(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

/** Giorno "YYYY-MM-DD" spostato di n giorni (calcolo su date locali, immune all'ora legale). */
export function addDays(day: string, n: number): string {
  const date = parseIsoDate(day);
  date.setDate(date.getDate() + n);
  return toIsoDay(date);
}

/** Giorni di calendario tra due date "YYYY-MM-DD" (to - from). */
export function daysBetween(from: string, to: string): number {
  return Math.round((parseIsoDate(to).getTime() - parseIsoDate(from).getTime()) / 86_400_000);
}
