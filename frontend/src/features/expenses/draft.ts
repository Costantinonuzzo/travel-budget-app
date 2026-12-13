import Decimal from "decimal.js";
import type { ItemCategory, TripItem } from "@/features/board-itinerary/api";
import type { Member } from "@/features/trips/api";
import { formatMoney, parseMoneyInput } from "@/utils/money";
import type { Expense, ExpenseInput, SplitMode } from "./api";

/** Persona che può pagare o dividere una spesa. */
export interface Person {
  user_id: string;
  display_name: string;
  /** Solo i confermati entrano nella divisione in parti uguali tra tutti. */
  confirmed: boolean;
}

/** Stato del form così come lo digita la persona (importi come testo, "35,50"). */
export interface ExpenseDraft {
  amount: string;
  description: string;
  category: ItemCategory | "";
  /** Giorno "YYYY-MM-DD". */
  date: string;
  /** "" = nessuna tappa collegata. */
  linkedItemId: string;
  isDeposit: boolean;
  payersMultiple: boolean;
  payer: string;
  payerAmounts: Record<string, string>;
  mode: SplitMode;
  selected: string[];
  percentages: Record<string, string>;
  exact: Record<string, string>;
}

export type DraftField = "amount" | "description" | "category" | "date";

export type Check = { ok: true; message: string } | { ok: false; message: string };

export interface DraftResult {
  errors: Partial<Record<DraftField, string>>;
  payers: Check;
  split: Check;
  /** Payload pronto per l'API, o null se qualcosa non va. */
  input: ExpenseInput | null;
}

const ZERO = new Decimal(0);
const HUNDRED = new Decimal(100);
const PERCENT_INPUT = /^\d{1,3}([.,]\d{1,2})?$/;

/** "40", "33,3" -> "40.00", "33.30"; null se non è una percentuale tra 0 e 100. */
export function parsePercentInput(text: string): string | null {
  const trimmed = text.trim();
  if (!PERCENT_INPUT.test(trimmed)) return null;
  const value = new Decimal(trimmed.replace(",", "."));
  return value.greaterThan(HUNDRED) ? null : value.toFixed(2);
}

function formatPercent(value: Decimal): string {
  return `${value.toFixed(2).replace(".", ",")}%`;
}

/** Importo in forma italiana per i campi del form ("640.00" -> "640,00"). */
export function toFieldAmount(value: string | Decimal): string {
  return new Decimal(value).toFixed(2).replace(".", ",");
}

function todayIso(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}

/** Viaggiatori attivi (confermati e in forse, esclusi i VIEWER) nell'ordine di ingresso. */
export function peopleFromMembers(members: readonly Member[]): Person[] {
  return members
    .filter(
      (m) => m.role !== "VIEWER" && (m.participation_status === "CONFIRMED" || m.participation_status === "MAYBE"),
    )
    .map((m) => ({
      user_id: m.user_id,
      display_name: m.display_name,
      confirmed: m.participation_status === "CONFIRMED",
    }));
}

export function emptyDraft(me: string): ExpenseDraft {
  return {
    amount: "",
    description: "",
    category: "",
    date: todayIso(),
    linkedItemId: "",
    isDeposit: false,
    payersMultiple: false,
    payer: me,
    payerAmounts: {},
    mode: "EQUAL",
    selected: [],
    percentages: {},
    exact: {},
  };
}

/** Quanto resta da pagare di una tappa secondo la stima (totale meno quanto già collegato). */
export function remainingEstimate(item: TripItem): Decimal | null {
  if (item.estimated_cost_original === null || item.paid_amount_base === null) return null;
  const cost = new Decimal(item.estimated_cost_original);
  const total = item.pricing_mode === "FIXED_PER_PERSON" ? cost.times(item.participants_count ?? 0) : cost;
  const remaining = total.minus(item.paid_amount_base);
  return remaining.greaterThan(0) ? remaining : null;
}

/** "Registra pagamento" dall'itinerario: tappa collegata, titolo, categoria e importo stimato. */
export function draftFromItem(me: string, item: TripItem): ExpenseDraft {
  const remaining = remainingEstimate(item);
  return {
    ...emptyDraft(me),
    description: item.title,
    category: item.category,
    linkedItemId: item.id,
    amount: remaining ? toFieldAmount(remaining) : "",
  };
}

export function draftFromExpense(expense: Expense): ExpenseDraft {
  const [firstPayer] = expense.payers;
  const owed = Object.fromEntries(expense.splits.map((s) => [s.user_id, toFieldAmount(s.amount_owed_base)]));
  return {
    amount: toFieldAmount(expense.amount_original),
    description: expense.description,
    category: expense.category,
    date: expense.expense_date.slice(0, 10),
    linkedItemId: expense.linked_item_id ?? "",
    isDeposit: expense.is_deposit,
    payersMultiple: expense.payers.length > 1,
    payer: firstPayer?.user_id ?? expense.created_by,
    payerAmounts: Object.fromEntries(expense.payers.map((p) => [p.user_id, toFieldAmount(p.amount_paid_base)])),
    mode: expense.split_mode,
    selected: expense.splits.map((s) => s.user_id),
    percentages: Object.fromEntries(
      expense.splits.map((s) => [s.user_id, s.share_value ? toFieldAmount(s.share_value) : ""]),
    ),
    exact: owed,
  };
}

/** Aggiunge chi è già nella spesa: resta modificabile anche se nel frattempo si è ritirato. */
export function withPeopleOf(people: readonly Person[], expense: Expense): Person[] {
  const result = [...people];
  for (const p of [...expense.payers, ...expense.splits]) {
    if (!result.some((person) => person.user_id === p.user_id)) {
      result.push({ user_id: p.user_id, display_name: p.display_name, confirmed: false });
    }
  }
  return result;
}

type Parsed = { ok: true; values: [string, string][] } | { ok: false; name: string };

/** Valori digitati per persona: i campi vuoti o a zero vengono ignorati. */
function parsePerPerson(
  values: Record<string, string>,
  people: readonly Person[],
  parse: (text: string) => string | null,
): Parsed {
  const result: [string, string][] = [];
  for (const person of people) {
    const text = values[person.user_id]?.trim() ?? "";
    if (text === "") continue;
    const parsed = parse(text);
    if (parsed === null) return { ok: false, name: person.display_name };
    if (!new Decimal(parsed).isZero()) result.push([person.user_id, parsed]);
  }
  return { ok: true, values: result };
}

function sumOf(values: readonly [string, string][]): Decimal {
  return values.reduce((acc, [, value]) => acc.plus(value), ZERO);
}

function gapMessage(difference: Decimal, currency: string, missing: string, extra: string): string {
  return difference.greaterThan(0)
    ? `${missing} ${formatMoney(difference, currency)}`
    : `${extra} ${formatMoney(difference.negated(), currency)}`;
}

function checkPayers(
  draft: ExpenseDraft,
  amount: Decimal | null,
  people: readonly Person[],
  currency: string,
): { check: Check; payers: ExpenseInput["payers"] } {
  if (!draft.payersMultiple) {
    const name = people.find((p) => p.user_id === draft.payer)?.display_name;
    if (!name) return { check: { ok: false, message: "Scegli chi ha pagato." }, payers: [] };
    const paid = amount ? amount.toFixed(2) : "0.00";
    return {
      check: { ok: true, message: `Ha pagato ${name}` },
      payers: [{ user_id: draft.payer, amount_paid_base: paid }],
    };
  }
  const parsed = parsePerPerson(draft.payerAmounts, people, parseMoneyInput);
  if (!parsed.ok) return { check: { ok: false, message: `Importo non valido per ${parsed.name}.` }, payers: [] };
  const payers = parsed.values.map(([user_id, amount_paid_base]) => ({ user_id, amount_paid_base }));
  if (payers.length === 0) return { check: { ok: false, message: "Indica quanto ha pagato ciascuno." }, payers };
  if (!amount) return { check: { ok: false, message: "Inserisci prima l'importo totale." }, payers };
  const difference = amount.minus(sumOf(parsed.values));
  if (!difference.isZero()) {
    return {
      check: { ok: false, message: gapMessage(difference, currency, "Mancano", "Hai indicato in più") },
      payers,
    };
  }
  return { check: { ok: true, message: "La somma pagata coincide con il totale." }, payers };
}

function perHead(amount: Decimal | null, count: number, currency: string): string {
  if (!amount || count === 0) return "";
  return `: circa ${formatMoney(amount.dividedBy(count).toDecimalPlaces(2), currency)} a testa`;
}

function checkSplit(
  draft: ExpenseDraft,
  amount: Decimal | null,
  people: readonly Person[],
  currency: string,
): { check: Check; fields: Pick<ExpenseInput, "participants" | "splits"> } {
  switch (draft.mode) {
    case "EQUAL": {
      const confirmed = people.filter((p) => p.confirmed);
      if (confirmed.length === 0) {
        return { check: { ok: false, message: "Nessun viaggiatore confermato: scegli «Solo alcuni»." }, fields: {} };
      }
      return {
        check: {
          ok: true,
          message: `Tra ${confirmed.length === 1 ? "1 confermato" : `${confirmed.length} confermati`}${perHead(amount, confirmed.length, currency)}`,
        },
        fields: {},
      };
    }
    case "SELECTIVE": {
      const participants = people.filter((p) => draft.selected.includes(p.user_id)).map((p) => p.user_id);
      if (participants.length === 0) return { check: { ok: false, message: "Scegli almeno una persona." }, fields: {} };
      return {
        check: {
          ok: true,
          message: `Tra ${participants.length === 1 ? "1 persona" : `${participants.length} persone`}${perHead(amount, participants.length, currency)}`,
        },
        fields: { participants },
      };
    }
    case "PERCENTAGE": {
      const parsed = parsePerPerson(draft.percentages, people, parsePercentInput);
      if (!parsed.ok)
        return { check: { ok: false, message: `Percentuale non valida per ${parsed.name}.` }, fields: {} };
      const total = sumOf(parsed.values);
      const splits = parsed.values.map(([user_id, share_value]) => ({ user_id, share_value }));
      if (!total.equals(HUNDRED)) {
        return {
          check: { ok: false, message: `Totale ${formatPercent(total)} su 100%` },
          fields: { splits },
        };
      }
      return { check: { ok: true, message: "Totale 100%" }, fields: { splits } };
    }
    case "EXACT": {
      const parsed = parsePerPerson(draft.exact, people, parseMoneyInput);
      if (!parsed.ok) return { check: { ok: false, message: `Importo non valido per ${parsed.name}.` }, fields: {} };
      const splits = parsed.values.map(([user_id, amount_owed_base]) => ({ user_id, amount_owed_base }));
      if (!amount) return { check: { ok: false, message: "Inserisci prima l'importo totale." }, fields: { splits } };
      const difference = amount.minus(sumOf(parsed.values));
      if (!difference.isZero()) {
        return {
          check: {
            ok: false,
            message: gapMessage(difference, currency, "Restano da assegnare", "Hai assegnato in più"),
          },
          fields: { splits },
        };
      }
      return { check: { ok: true, message: "Le quote coincidono con il totale." }, fields: { splits } };
    }
  }
}

/** Controlla il form e, se tutto quadra, costruisce il payload per l'API. */
export function validateDraft(draft: ExpenseDraft, people: readonly Person[], currency: string): DraftResult {
  const errors: DraftResult["errors"] = {};
  const amountText = parseMoneyInput(draft.amount);
  const amount = amountText && !new Decimal(amountText).isZero() ? new Decimal(amountText) : null;
  if (!amount) errors.amount = "Inserisci un importo maggiore di zero, ad esempio 45 o 12,50.";
  const description = draft.description.trim();
  if (description === "") errors.description = "Scrivi una breve descrizione.";
  else if (description.length > 200) errors.description = "Massimo 200 caratteri.";
  if (draft.category === "") errors.category = "Scegli una categoria.";
  if (!/^\d{4}-\d{2}-\d{2}$/.test(draft.date)) errors.date = "Indica la data della spesa.";

  const payers = checkPayers(draft, amount, people, currency);
  const split = checkSplit(draft, amount, people, currency);
  const valid = Object.keys(errors).length === 0 && payers.check.ok && split.check.ok;
  return {
    errors,
    payers: payers.check,
    split: split.check,
    input:
      valid && amount && draft.category !== ""
        ? {
            description,
            category: draft.category,
            // Il giorno conta, non l'ora: mezzogiorno UTC resta lo stesso giorno in ogni fuso
            expense_date: `${draft.date}T12:00:00Z`,
            amount_original: amount.toFixed(2),
            split_mode: draft.mode,
            payers: payers.payers,
            ...split.fields,
            linked_item_id: draft.linkedItemId || null,
            is_deposit: draft.linkedItemId !== "" && draft.isDeposit,
          }
        : null,
  };
}
