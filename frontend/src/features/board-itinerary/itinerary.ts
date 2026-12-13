import { addDays, daysBetween, wallClockDay } from "@/utils/date";
import type { TripItem } from "./api";

export interface ItineraryDay {
  day: string;
  /** "Giorno N" contato dall'inizio del viaggio; null se il viaggio non ha date o il giorno è prima. */
  dayNumber: number | null;
  /** Tappe di più giorni (alloggi, noleggi) che coprono questo giorno. */
  stays: TripItem[];
  /** Tappe che iniziano in questo giorno, in ordine di orario. */
  items: TripItem[];
}

export interface Itinerary {
  days: ItineraryDay[];
  undated: TripItem[];
  toReschedule: TripItem[];
}

const MAX_STAY_DAYS = 60;

const byStart = (a: TripItem, b: TripItem) => (a.start_datetime ?? "").localeCompare(b.start_datetime ?? "");

/** Organizza le tappe confermate per giorno; quelle da riprogrammare restano a parte. */
export function buildItinerary(items: readonly TripItem[], tripStart: string | null): Itinerary {
  const toReschedule = items.filter((item) => item.status === "NEEDS_RESCHEDULE").sort(byStart);
  const confirmed = items.filter((item) => item.status === "CONFIRMED");
  const undated = confirmed.filter((item) => item.start_datetime === null);
  const days = new Map<string, ItineraryDay>();

  const dayEntry = (day: string): ItineraryDay => {
    let entry = days.get(day);
    if (!entry) {
      const offset = tripStart ? daysBetween(tripStart, day) : -1;
      entry = {
        day,
        dayNumber: offset >= 0 ? offset + 1 : null,
        stays: [],
        items: [],
      };
      days.set(day, entry);
    }
    return entry;
  };

  for (const item of confirmed.filter((i) => i.start_datetime !== null).sort(byStart)) {
    const first = wallClockDay(item.start_datetime as string);
    if (item.is_multi_day && item.end_datetime) {
      const span = Math.min(daysBetween(first, wallClockDay(item.end_datetime)), MAX_STAY_DAYS);
      for (let offset = 0; offset <= span; offset++) dayEntry(addDays(first, offset)).stays.push(item);
    } else {
      dayEntry(first).items.push(item);
    }
  }

  return {
    days: [...days.values()].sort((a, b) => a.day.localeCompare(b.day)),
    undated,
    toReschedule,
  };
}
