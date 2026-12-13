import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/api/client";

export const ITEM_CATEGORIES = ["TRANSPORT", "ACCOMMODATION", "ACTIVITY", "FOOD", "OTHER"] as const;
export const PRICING_MODES = ["TOTAL_SHARED", "FIXED_PER_PERSON"] as const;
export const VOTE_VALUES = ["APPROVE", "NEUTRAL", "OPPOSE"] as const;

export type ItemCategory = (typeof ITEM_CATEGORIES)[number];
export type PricingMode = (typeof PRICING_MODES)[number];
export type VoteValue = (typeof VOTE_VALUES)[number];
export type ItemStatus = "PROPOSAL" | "CONFIRMED" | "NEEDS_RESCHEDULE";
/** DEPOSIT: finora solo acconti. PAID: c'è un pagamento completo collegato. */
export type PaymentStatus = "UNPAID" | "DEPOSIT" | "PAID";

export interface VoteSummary {
  approve: number;
  neutral: number;
  oppose: number;
}

export interface TripItem {
  id: string;
  title: string;
  category: ItemCategory;
  status: ItemStatus;
  pricing_mode: PricingMode;
  external_url: string | null;
  image_url: string | null;
  location_name: string | null;
  latitude: string | null;
  longitude: string | null;
  is_multi_day: boolean;
  /** Ora "da orologio" della destinazione, in UTC nominale: mostrarla senza conversioni. */
  start_datetime: string | null;
  end_datetime: string | null;
  created_by: string;
  created_by_name: string;
  created_at: string;
  updated_at: string;
  // Dati economici e voti: null per i VIEWER
  estimated_cost_original: string | null;
  original_currency: string | null;
  estimated_cost_base: string | null;
  share_per_person: string | null;
  participants_count: number | null;
  my_participation: boolean | null;
  votes: VoteSummary | null;
  my_vote: VoteValue | null;
  /** Somma delle spese collegate (acconti e saldo). */
  paid_amount_base: string | null;
  payment_status: PaymentStatus | null;
}

export interface ItemInput {
  title: string;
  category: ItemCategory;
  pricing_mode: PricingMode;
  estimated_cost_original: string;
  external_url: string | null;
  location_name: string | null;
  is_multi_day: boolean;
  start_datetime: string | null;
  end_datetime: string | null;
}

export const itemKeys = {
  list: (tripId: string) => ["items", tripId] as const,
};

const itemsPath = (tripId: string, suffix = "") => `/trips/${encodeURIComponent(tripId)}/items${suffix}`;
const itemPath = (tripId: string, itemId: string, suffix = "") =>
  itemsPath(tripId, `/${encodeURIComponent(itemId)}${suffix}`);

/** Tutte le schede visibili: lavagna e itinerario si filtrano dalla stessa cache. */
export const itemsQuery = (tripId: string) =>
  queryOptions({
    queryKey: itemKeys.list(tripId),
    queryFn: () => apiFetch<TripItem[]>(itemsPath(tripId)),
  });

export const createItem = (tripId: string, input: ItemInput) =>
  apiFetch<TripItem>(itemsPath(tripId), { method: "POST", json: input });

export const updateItem = (tripId: string, itemId: string, input: Partial<ItemInput>) =>
  apiFetch<TripItem>(itemPath(tripId, itemId), {
    method: "PATCH",
    json: input,
  });

export const deleteItem = (tripId: string, itemId: string) =>
  apiFetch<void>(itemPath(tripId, itemId), { method: "DELETE" });

export const voteItem = (tripId: string, itemId: string, vote: VoteValue) =>
  apiFetch<TripItem>(itemPath(tripId, itemId, "/vote"), {
    method: "PUT",
    json: { vote },
  });

export const confirmItem = (tripId: string, itemId: string) =>
  apiFetch<TripItem>(itemPath(tripId, itemId, "/confirm"), { method: "POST" });

export const setItemParticipation = (tripId: string, itemId: string, isParticipating: boolean) =>
  apiFetch<TripItem>(itemPath(tripId, itemId, "/participation"), {
    method: "PUT",
    json: { is_participating: isParticipating },
  });
