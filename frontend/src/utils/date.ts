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
