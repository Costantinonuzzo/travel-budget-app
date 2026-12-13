import Decimal from "decimal.js";

/**
 * Gli importi arrivano dall'API come stringhe decimali ("125.50"): mai usare number
 * per fare calcoli sui soldi.
 */
export type MoneyInput = string | Decimal;

export function toDecimal(value: MoneyInput): Decimal {
  return new Decimal(value);
}

/** "1234.5" -> "1.234,50 €" (formattazione italiana, senza passare da number). */
export function formatMoney(amount: MoneyInput, currency = "EUR"): string {
  const exact = toDecimal(amount).toFixed(2) as `${number}`;
  return new Intl.NumberFormat("it-IT", {
    style: "currency",
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(exact);
}

/** Somma esatta di importi decimali. */
export function sumMoney(amounts: readonly MoneyInput[]): Decimal {
  return amounts.reduce<Decimal>((acc, curr) => acc.plus(toDecimal(curr)), new Decimal(0));
}

/** Verifica la quadratura esatta tra le quote e il totale della spesa. */
export function isBalanced(parts: readonly MoneyInput[], expectedTotal: MoneyInput): boolean {
  return sumMoney(parts).equals(toDecimal(expectedTotal));
}

const MONEY_INPUT = /^\d{1,10}([.,]\d{1,2})?$/;

/**
 * Importo digitato da una persona ("850", "850,5", "850.50") -> stringa per l'API ("850.50").
 * Ritorna null se il testo non è un importo valido non negativo con al massimo 2 decimali.
 */
export function parseMoneyInput(text: string): string | null {
  const trimmed = text.trim();
  if (!MONEY_INPUT.test(trimmed)) return null;
  return toDecimal(trimmed.replace(",", ".")).toFixed(2);
}
