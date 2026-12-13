import type { ItemCategory, ItemStatus, PricingMode, VoteValue } from "./api";

export const CATEGORY_LABELS: Record<ItemCategory, string> = {
  TRANSPORT: "Trasporti",
  ACCOMMODATION: "Alloggi",
  ACTIVITY: "Attività",
  FOOD: "Cibo",
  OTHER: "Altro",
};

export const PRICING_LABELS: Record<PricingMode, { title: string; description: string }> = {
  TOTAL_SHARED: {
    title: "Costo totale da dividere",
    description: "Es. appartamento o auto: il totale si divide tra chi partecipa.",
  },
  FIXED_PER_PERSON: {
    title: "Prezzo a persona",
    description: "Es. biglietto o menù fisso: ognuno paga lo stesso importo.",
  },
};

export const VOTE_LABELS: Record<VoteValue, string> = {
  APPROVE: "Favorevole",
  NEUTRAL: "Indifferente",
  OPPOSE: "Contrario",
};

export const ITEM_STATUS_LABELS: Record<ItemStatus, string> = {
  PROPOSAL: "Proposta",
  CONFIRMED: "Confermata",
  NEEDS_RESCHEDULE: "Da riprogrammare",
};

/** Messaggi italiani per gli errori di dominio delle schede. */
export const ITEM_ERROR_MESSAGES: Record<string, string> = {
  ITEM_NOT_VOTABLE: "Questa proposta è già stata decisa: non si può più votare.",
  ITEM_OUTSIDE_TRIP_DATES: "La tappa cade fuori dalle date del viaggio: sposta l'orario prima di confermarla.",
  RESOURCE_NOT_FOUND: "Questa scheda non esiste più: forse qualcuno l'ha appena eliminata.",
};
