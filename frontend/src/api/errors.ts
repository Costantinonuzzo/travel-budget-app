import { ApiClientError } from "@/api/client";

/** Messaggi validi in tutta l'app; ogni form può aggiungere i suoi. */
const COMMON_MESSAGES: Record<string, string> = {
  RATE_LIMITED: "Troppi tentativi. Riprova tra qualche minuto.",
  INVITE_EXPIRED: "Questo link di invito è scaduto: chiedi all'organizzatore di generarne uno nuovo.",
  FORBIDDEN_ROLE: "Il tuo ruolo nel viaggio non consente questa operazione.",
};

export interface FieldError {
  field: string;
  message: string;
}

/** Messaggio generale da mostrare in testa a un form o in un avviso. */
export function describeApiError(error: unknown, messages: Record<string, string> = {}): string {
  if (error instanceof ApiClientError) {
    return messages[error.code] ?? COMMON_MESSAGES[error.code] ?? error.message;
  }
  if (error instanceof TypeError) return "Impossibile contattare il server. Controlla la connessione.";
  return "Si è verificato un errore imprevisto. Riprova.";
}

/** Errori di validazione del server associati ai campi del form. */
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

export function isApiError(error: unknown, status: number): error is ApiClientError {
  return error instanceof ApiClientError && error.status === status;
}
