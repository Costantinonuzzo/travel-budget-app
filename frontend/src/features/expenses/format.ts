import type { Expense } from "./api";

const dayFormat = new Intl.DateTimeFormat("it-IT", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

/** "11 ago 2026": il giorno della spesa è la sua data UTC. */
export function formatExpenseDate(iso: string): string {
  return dayFormat.format(new Date(iso));
}

const names = new Intl.ListFormat("it-IT", { style: "long", type: "conjunction" });

/** "Pagato da te", "Pagato da Marco e Giulia". */
export function payersText(expense: Expense, me: string): string {
  return `Pagato da ${names.format(expense.payers.map((p) => (p.user_id === me ? "te" : p.display_name)))}`;
}
