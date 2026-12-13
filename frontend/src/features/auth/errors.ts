import { ApiClientError } from "@/api/client";

const MESSAGES: Record<string, string> = {
  INVALID_CREDENTIALS: "Email o password non corretti.",
  EMAIL_ALREADY_REGISTERED: "Esiste già un account con questa email. Prova ad accedere.",
  RATE_LIMITED: "Troppi tentativi. Riprova tra qualche minuto.",
};

export interface FieldError {
  field: string;
  message: string;
}

/** Messaggio generale da mostrare in testa al form. */
export function describeAuthError(error: unknown): string {
  if (error instanceof ApiClientError) return MESSAGES[error.code] ?? error.message;
  if (error instanceof TypeError) return "Impossibile contattare il server. Controlla la connessione.";
  return "Si è verificato un errore imprevisto. Riprova.";
}

/** Errori di validazione del server associati ai campi del form (es. password debole). */
export function serverFieldErrors(error: unknown): FieldError[] {
  if (!(error instanceof ApiClientError) || error.code !== "VALIDATION_ERROR") return [];
  const fields = error.details.fields;
  if (!Array.isArray(fields)) return [];
  return fields.flatMap((item: unknown) => {
    if (typeof item !== "object" || item === null) return [];
    const { loc, msg } = item as { loc?: unknown; msg?: unknown };
    if (!Array.isArray(loc) || typeof msg !== "string") return [];
    const field = (loc as unknown[]).at(-1);
    // Pydantic antepone "Value error, " ai messaggi dei validatori personalizzati
    return typeof field === "string" ? [{ field, message: msg.replace(/^Value error, /, "") }] : [];
  });
}
