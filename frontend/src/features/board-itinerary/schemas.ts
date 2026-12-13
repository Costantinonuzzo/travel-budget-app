import { z } from "zod";
import { isWallClock, wallClockToIso } from "@/utils/date";
import { parseMoneyInput } from "@/utils/money";
import { ITEM_CATEGORIES, PRICING_MODES } from "./api";

/** Accetta anche "booking.com/..." aggiungendo https://; rifiuta ogni schema diverso da http/https. */
export function normalizeUrl(text: string): string | null {
  const trimmed = text.trim();
  if (trimmed === "") return null;
  const candidate = /^[a-z][a-z0-9+.-]*:/i.test(trimmed) ? trimmed : `https://${trimmed}`;
  try {
    const url = new URL(candidate);
    if (url.protocol !== "http:" && url.protocol !== "https:") return null;
    if (!url.hostname.includes(".") && url.hostname !== "localhost") return null;
    return url.href;
  } catch {
    return null;
  }
}

const wallClock = z
  .string()
  .refine((text) => text === "" || isWallClock(text), {
    error: "Data e ora non valide.",
  })
  .transform(wallClockToIso);

export const itemFormSchema = z
  .object({
    title: z
      .string()
      .trim()
      .min(1, { error: "Dai un titolo alla proposta." })
      .max(200, { error: "Massimo 200 caratteri." }),
    category: z.string().pipe(z.enum(ITEM_CATEGORIES, { error: "Scegli una categoria." })),
    pricing_mode: z
      .string()
      .nullable()
      .transform((value) => value ?? "")
      .pipe(z.enum(PRICING_MODES, { error: "Scegli come si divide il costo." })),
    estimated_cost_original: z
      .string()
      .trim()
      .refine((text) => text === "" || parseMoneyInput(text) !== null, {
        error: "Inserisci un importo valido, ad esempio 120 o 35,50.",
      })
      .transform((text) => (text === "" ? "0.00" : (parseMoneyInput(text) ?? "0.00"))),
    external_url: z
      .string()
      .max(2000, { error: "Link troppo lungo." })
      .refine((text) => text.trim() === "" || normalizeUrl(text) !== null, {
        error: "Inserisci un link web valido, ad esempio https://www.booking.com/…",
      })
      .transform(normalizeUrl),
    location_name: z
      .string()
      .trim()
      .max(200, { error: "Massimo 200 caratteri." })
      .transform((text) => (text === "" ? null : text)),
    is_multi_day: z.boolean(),
    start_datetime: wallClock,
    end_datetime: wallClock,
  })
  .refine((data) => data.end_datetime === null || data.start_datetime !== null, {
    path: ["start_datetime"],
    error: "Indica anche quando inizia.",
  })
  .refine((data) => !data.start_datetime || !data.end_datetime || data.end_datetime >= data.start_datetime, {
    path: ["end_datetime"],
    error: "La fine non può precedere l'inizio.",
  });

export type ItemFormInput = z.input<typeof itemFormSchema>;
export type ItemFormValues = z.output<typeof itemFormSchema>;

export const EMPTY_ITEM_FORM: ItemFormInput = {
  title: "",
  category: "",
  pricing_mode: null,
  estimated_cost_original: "",
  external_url: "",
  location_name: "",
  is_multi_day: false,
  start_datetime: "",
  end_datetime: "",
};
