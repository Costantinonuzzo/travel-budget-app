import { useOutletContext } from "react-router";
import type { TripDetail } from "./api";

/** Il viaggio caricato da TripShell, condiviso con le sue schede (panoramica, proposte, itinerario). */
export function useTrip(): TripDetail {
  return useOutletContext<TripDetail>();
}
