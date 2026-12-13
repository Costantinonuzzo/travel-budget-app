import { describe, expect, it } from "vitest";
import { expense, tripItem } from "@/test/fixtures";
import {
  draftFromExpense,
  draftFromItem,
  emptyDraft,
  type ExpenseDraft,
  parsePercentInput,
  type Person,
  validateDraft,
  withPeopleOf,
} from "./draft";

const PEOPLE: Person[] = [
  { user_id: "u-1", display_name: "Marco", confirmed: true },
  { user_id: "u-2", display_name: "Giulia", confirmed: false },
  { user_id: "u-3", display_name: "Luca", confirmed: true },
];

function draft(overrides: Partial<ExpenseDraft> = {}): ExpenseDraft {
  return {
    ...emptyDraft("u-1"),
    amount: "90",
    description: " Cena ",
    category: "FOOD",
    date: "2026-08-11",
    ...overrides,
  };
}

describe("validateDraft", () => {
  it("divide in parti uguali tra i confermati con chi registra come pagante", () => {
    const result = validateDraft(draft(), PEOPLE, "EUR");

    expect(result.split.ok).toBe(true);
    expect(result.split.message).toMatch(/Tra 2 confermati: circa 45,00\s€ a testa/);
    expect(result.input).toEqual({
      description: "Cena",
      category: "FOOD",
      expense_date: "2026-08-11T12:00:00Z",
      amount_original: "90.00",
      split_mode: "EQUAL",
      payers: [{ user_id: "u-1", amount_paid_base: "90.00" }],
      linked_item_id: null,
      is_deposit: false,
    });
  });

  it("segnala i campi mancanti", () => {
    const result = validateDraft(draft({ amount: "0", description: "  ", category: "" }), PEOPLE, "EUR");

    expect(Object.keys(result.errors).sort()).toEqual(["amount", "category", "description"]);
    expect(result.input).toBeNull();
  });

  it("controlla la somma di più paganti", () => {
    const missing = validateDraft(
      draft({ payersMultiple: true, payerAmounts: { "u-1": "50", "u-3": "30" } }),
      PEOPLE,
      "EUR",
    );
    const exact = validateDraft(
      draft({ payersMultiple: true, payerAmounts: { "u-1": "50", "u-3": "40", "u-2": "" } }),
      PEOPLE,
      "EUR",
    );

    expect(missing.payers.ok).toBe(false);
    expect(missing.payers.message).toMatch(/Mancano 10,00\s€/);
    expect(exact.payers.ok).toBe(true);
    expect(exact.input?.payers).toEqual([
      { user_id: "u-1", amount_paid_base: "50.00" },
      { user_id: "u-3", amount_paid_base: "40.00" },
    ]);
  });

  it("divide solo tra le persone scelte", () => {
    const none = validateDraft(draft({ mode: "SELECTIVE" }), PEOPLE, "EUR");
    const two = validateDraft(draft({ mode: "SELECTIVE", selected: ["u-2", "u-1"] }), PEOPLE, "EUR");

    expect(none.split).toEqual({ ok: false, message: "Scegli almeno una persona." });
    expect(two.input?.participants).toEqual(["u-1", "u-2"]);
  });

  it("vuole percentuali che arrivano a 100", () => {
    const partial = validateDraft(
      draft({ mode: "PERCENTAGE", percentages: { "u-1": "60", "u-3": "30" } }),
      PEOPLE,
      "EUR",
    );
    const full = validateDraft(
      draft({ mode: "PERCENTAGE", percentages: { "u-1": "60", "u-3": "40", "u-2": "0" } }),
      PEOPLE,
      "EUR",
    );

    expect(partial.split).toEqual({ ok: false, message: "Totale 90,00% su 100%" });
    expect(full.input?.splits).toEqual([
      { user_id: "u-1", share_value: "60.00" },
      { user_id: "u-3", share_value: "40.00" },
    ]);
  });

  it("vuole importi esatti che coincidono con il totale", () => {
    const over = validateDraft(draft({ mode: "EXACT", exact: { "u-1": "60", "u-3": "40" } }), PEOPLE, "EUR");
    const wrong = validateDraft(draft({ mode: "EXACT", exact: { "u-1": "6O" } }), PEOPLE, "EUR");
    const right = validateDraft(draft({ mode: "EXACT", exact: { "u-1": "60", "u-3": "30" } }), PEOPLE, "EUR");

    expect(over.split.message).toMatch(/Hai assegnato in più 10,00\s€/);
    expect(wrong.split).toEqual({ ok: false, message: "Importo non valido per Marco." });
    expect(right.input?.splits).toEqual([
      { user_id: "u-1", amount_owed_base: "60.00" },
      { user_id: "u-3", amount_owed_base: "30.00" },
    ]);
  });

  it("l'acconto vale solo con una tappa collegata", () => {
    const unlinked = validateDraft(draft({ isDeposit: true }), PEOPLE, "EUR");
    const linked = validateDraft(draft({ isDeposit: true, linkedItemId: "i-1" }), PEOPLE, "EUR");

    expect(unlinked.input?.is_deposit).toBe(false);
    expect(linked.input).toMatchObject({ linked_item_id: "i-1", is_deposit: true });
  });
});

describe("bozze precompilate", () => {
  it("dalla tappa propone quanto resta da pagare", () => {
    const fresh = draftFromItem("u-1", tripItem({ status: "CONFIRMED", estimated_cost_original: "800.00" }));
    const withDeposit = draftFromItem(
      "u-1",
      tripItem({ estimated_cost_original: "800.00", paid_amount_base: "200.00", payment_status: "DEPOSIT" }),
    );
    const perPerson = draftFromItem(
      "u-1",
      tripItem({ pricing_mode: "FIXED_PER_PERSON", estimated_cost_original: "25.00", participants_count: 3 }),
    );

    expect(fresh).toMatchObject({
      description: "Cena da Ramiro",
      category: "FOOD",
      linkedItemId: "i-1",
      amount: "800,00",
    });
    expect(withDeposit.amount).toBe("600,00");
    expect(perPerson.amount).toBe("75,00");
  });

  it("dalla spesa ricostruisce paganti e quote", () => {
    const source = expense({
      split_mode: "PERCENTAGE",
      splits: [
        { user_id: "u-1", display_name: "Marco", amount_owed_base: "54.00", share_value: "60.0000" },
        { user_id: "u-9", display_name: "Sara", amount_owed_base: "36.00", share_value: "40.0000" },
      ],
    });

    const result = draftFromExpense(source);

    expect(result).toMatchObject({
      amount: "90,00",
      date: "2026-08-11",
      payer: "u-1",
      payersMultiple: false,
      mode: "PERCENTAGE",
      percentages: { "u-1": "60,00", "u-9": "40,00" },
    });
    // Sara si è ritirata ma resta nella spesa: il form deve poterla mostrare
    expect(withPeopleOf(PEOPLE, source).map((p) => p.display_name)).toEqual(["Marco", "Giulia", "Luca", "Sara"]);
  });
});

describe("parsePercentInput", () => {
  it("accetta percentuali tra 0 e 100 con al massimo due decimali", () => {
    expect(parsePercentInput("33,33")).toBe("33.33");
    expect(parsePercentInput("100")).toBe("100.00");
    expect(parsePercentInput("100,01")).toBeNull();
    expect(parsePercentInput("12.345")).toBeNull();
  });
});
