import type { SplitMode } from "./api";

export const SPLIT_MODE_LABELS: Record<SplitMode, string> = {
  EQUAL: "In parti uguali",
  SELECTIVE: "Solo alcuni",
  PERCENTAGE: "Percentuali",
  EXACT: "Importi esatti",
};

/** Messaggi italiani per gli errori di dominio delle spese. */
export const EXPENSE_ERROR_MESSAGES: Record<string, string> = {
  PAYERS_SUM_MISMATCH: "La somma di chi ha pagato non coincide con il totale.",
  SPLIT_SUM_MISMATCH: "Le quote non coincidono con il totale della spesa.",
  IDEMPOTENCY_KEY_REUSED: "Questa spesa risulta già inviata con dati diversi: chiudi il form e riaprilo.",
  MEMBER_NOT_ACTIVE: "Ti sei ritirato dal viaggio: puoi consultare le spese ma non modificarle.",
  RESOURCE_NOT_FOUND: "Questa spesa non esiste più: forse qualcuno l'ha appena eliminata.",
  FORBIDDEN_ROLE: "Puoi modificare solo le spese che hai inserito o pagato.",
};
