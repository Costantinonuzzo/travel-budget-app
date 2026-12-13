import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/api/client";
import type { ItemCategory } from "@/features/board-itinerary/api";

export const SPLIT_MODES = ["EQUAL", "SELECTIVE", "PERCENTAGE", "EXACT"] as const;
export type SplitMode = (typeof SPLIT_MODES)[number];

export interface ExpensePayer {
  user_id: string;
  display_name: string;
  amount_paid_base: string;
}

export interface ExpenseSplit {
  user_id: string;
  display_name: string;
  amount_owed_base: string;
  /** Percentuale con PERCENTAGE, altrimenti null. */
  share_value: string | null;
}

export interface Expense {
  id: string;
  description: string;
  category: ItemCategory;
  /** Data della spesa: il giorno è la data UTC (il client invia sempre le 12:00Z). */
  expense_date: string;
  amount_original: string;
  currency_original: string;
  exchange_rate_frozen: string;
  amount_base: string;
  is_bank_override: boolean;
  split_mode: SplitMode;
  linked_item_id: string | null;
  linked_item_title: string | null;
  is_deposit: boolean;
  payers: ExpensePayer[];
  splits: ExpenseSplit[];
  my_share: string;
  created_by: string;
  created_by_name: string;
  created_at: string;
  updated_at: string;
}

export interface ExpenseInput {
  description: string;
  category: ItemCategory;
  expense_date: string;
  amount_original: string;
  split_mode: SplitMode;
  payers: { user_id: string; amount_paid_base: string }[];
  participants?: string[];
  splits?: { user_id: string; share_value?: string; amount_owed_base?: string }[];
  linked_item_id: string | null;
  is_deposit: boolean;
}

export const expenseKeys = {
  list: (tripId: string) => ["expenses", tripId] as const,
};

const expensesPath = (tripId: string, suffix = "") => `/trips/${encodeURIComponent(tripId)}/expenses${suffix}`;
const expensePath = (tripId: string, expenseId: string) => expensesPath(tripId, `/${encodeURIComponent(expenseId)}`);

/** Tutte le spese attive: filtri e totali si calcolano dalla stessa cache. */
export const expensesQuery = (tripId: string) =>
  queryOptions({
    queryKey: expenseKeys.list(tripId),
    queryFn: () => apiFetch<Expense[]>(expensesPath(tripId)),
  });

/** La chiave di idempotenza nasce all'apertura del form: un doppio clic non duplica la spesa. */
export const createExpense = (tripId: string, input: ExpenseInput, idempotencyKey: string) =>
  apiFetch<Expense>(expensesPath(tripId), { method: "POST", json: input, idempotencyKey });

export const updateExpense = (tripId: string, expenseId: string, input: ExpenseInput) =>
  apiFetch<Expense>(expensePath(tripId, expenseId), { method: "PATCH", json: input });

export const deleteExpense = (tripId: string, expenseId: string) =>
  apiFetch<void>(expensePath(tripId, expenseId), { method: "DELETE" });
