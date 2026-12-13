import { describeApiError } from "@/api/errors";

export { type FieldError, serverFieldErrors } from "@/api/errors";

const AUTH_MESSAGES: Record<string, string> = {
  INVALID_CREDENTIALS: "Email o password non corretti.",
  EMAIL_ALREADY_REGISTERED: "Esiste già un account con questa email. Prova ad accedere.",
};

/** Messaggio generale da mostrare in testa al form di accesso o registrazione. */
export function describeAuthError(error: unknown): string {
  return describeApiError(error, AUTH_MESSAGES);
}
