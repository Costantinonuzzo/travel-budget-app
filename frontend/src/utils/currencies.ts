/** Valute proposte nei form; il backend accetta qualsiasi codice ISO 4217. */
export const COMMON_CURRENCIES = [
  "EUR",
  "USD",
  "GBP",
  "CHF",
  "JPY",
  "CAD",
  "AUD",
  "SEK",
  "NOK",
  "DKK",
  "PLN",
  "CZK",
  "HUF",
  "TRY",
  "MAD",
  "THB",
] as const;

export function currencyOptions(current?: string): string[] {
  const list: string[] = [...COMMON_CURRENCIES];
  if (current && !list.includes(current)) list.unshift(current);
  return list;
}
