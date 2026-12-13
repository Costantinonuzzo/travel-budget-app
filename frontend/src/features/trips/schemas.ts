import { z } from "zod";
import { parseMoneyInput } from "@/utils/money";

/** Campo budget facoltativo: testo libero ("850", "850,50") -> stringa API o null. */
export const optionalMoney = z
  .string()
  .trim()
  .refine((text) => text === "" || parseMoneyInput(text) !== null, {
    error: "Inserisci un importo valido, ad esempio 850 o 850,50.",
  })
  .transform((text) => (text === "" ? null : parseMoneyInput(text)));

const optionalDate = z
  .string()
  .transform((text) => (text === "" ? null : text))
  .refine((value) => value === null || /^\d{4}-\d{2}-\d{2}$/.test(value), { error: "Data non valida." });

export const tripFormSchema = z
  .object({
    title: z
      .string()
      .trim()
      .min(1, { error: "Dai un nome al viaggio." })
      .max(150, { error: "Massimo 150 caratteri." }),
    destination: z
      .string()
      .trim()
      .max(150, { error: "Massimo 150 caratteri." })
      .transform((text) => (text === "" ? null : text)),
    start_date: optionalDate,
    end_date: optionalDate,
    base_currency: z.string().regex(/^[A-Z]{3}$/, { error: "Scegli una valuta." }),
    budgets_public: z.boolean(),
    personal_budget_limit: optionalMoney,
  })
  .refine((data) => !data.start_date || !data.end_date || data.end_date >= data.start_date, {
    path: ["end_date"],
    error: "La data di fine non può precedere quella di inizio.",
  });

export type TripFormInput = z.input<typeof tripFormSchema>;
export type TripFormValues = z.output<typeof tripFormSchema>;

export const participationSchema = z.object({
  participation_status: z.enum(["CONFIRMED", "MAYBE"]),
  personal_budget_limit: optionalMoney,
});

export type ParticipationInput = z.input<typeof participationSchema>;
export type ParticipationValues = z.output<typeof participationSchema>;
