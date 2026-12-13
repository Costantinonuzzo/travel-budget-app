import { formatWallClock, formatWallClockTime, wallClockDay } from "@/utils/date";
import type { TripItem } from "./api";

/** Più favorevoli e meno contrari in cima; a parità, la proposta più vecchia. */
export function compareProposals(a: TripItem, b: TripItem): number {
  const score = (item: TripItem) => (item.votes ? item.votes.approve - item.votes.oppose : 0);
  return (
    score(b) - score(a) || (b.votes?.approve ?? 0) - (a.votes?.approve ?? 0) || a.created_at.localeCompare(b.created_at)
  );
}

/** Dentro un giorno dell'itinerario l'inizio è già a fianco: "fino alle 22:30" o "fino a mer 12 ago, 01:00". */
export function formatItemUntil(item: TripItem): string | null {
  if (!item.start_datetime || !item.end_datetime) return null;
  return wallClockDay(item.start_datetime) === wallClockDay(item.end_datetime)
    ? `fino alle ${formatWallClockTime(item.end_datetime)}`
    : `fino a ${formatWallClock(item.end_datetime)}`;
}

/** "sab 11 lug, 20:30 – 22:30" oppure "ven 10 lug, 15:00 – mar 14 lug, 11:00". */
export function formatItemWhen(item: TripItem): string | null {
  if (!item.start_datetime) return null;
  const start = formatWallClock(item.start_datetime);
  if (!item.end_datetime) return start;
  const sameDay = wallClockDay(item.start_datetime) === wallClockDay(item.end_datetime);
  return `${start} – ${sameDay ? formatWallClockTime(item.end_datetime) : formatWallClock(item.end_datetime)}`;
}
