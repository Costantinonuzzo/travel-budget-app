import { type QueryClient, useQueryClient } from "@tanstack/react-query";
import { isoToWallClock } from "@/utils/date";
import { itemKeys, type TripItem } from "./api";
import type { ItemFormInput } from "./schemas";

/** Aggiorna la cache delle schede con la risposta del server, senza rifare la richiesta. */
export function useItemsCache(tripId: string) {
  const queryClient = useQueryClient();
  const key = itemKeys.list(tripId);
  return {
    upsert: (item: TripItem) =>
      queryClient.setQueryData<TripItem[]>(key, (old) => {
        if (!old) return [item];
        return old.some((i) => i.id === item.id) ? old.map((i) => (i.id === item.id ? item : i)) : [...old, item];
      }),
    remove: (itemId: string) => queryClient.setQueryData<TripItem[]>(key, (old) => old?.filter((i) => i.id !== itemId)),
    refresh: () => queryClient.invalidateQueries({ queryKey: key }),
  };
}

/** Dopo un cambio di date, partecipazione o ruolo le quote e gli stati delle schede cambiano. */
export function invalidateItems(queryClient: QueryClient, tripId: string) {
  return queryClient.invalidateQueries({ queryKey: itemKeys.list(tripId) });
}

export function formValuesFromItem(item: TripItem): ItemFormInput {
  return {
    title: item.title,
    category: item.category,
    pricing_mode: item.pricing_mode,
    // Nel campo l'importo si mostra all'italiana ("35,50")
    estimated_cost_original: item.estimated_cost_original?.replace(".", ",") ?? "",
    external_url: item.external_url ?? "",
    location_name: item.location_name ?? "",
    is_multi_day: item.is_multi_day,
    start_datetime: item.start_datetime ? isoToWallClock(item.start_datetime) : "",
    end_datetime: item.end_datetime ? isoToWallClock(item.end_datetime) : "",
  };
}
