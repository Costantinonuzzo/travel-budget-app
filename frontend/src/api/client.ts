import { useAuthStore } from "@/stores/authStore";

export const API_BASE_URL: string = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  };
}

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown>;

  constructor(status: number, body: ApiErrorBody) {
    super(body.error.message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = body.error.code;
    this.details = body.error.details ?? {};
  }
}

interface RefreshResponse {
  access_token: string;
}

function isApiErrorBody(value: unknown): value is ApiErrorBody {
  if (typeof value !== "object" || value === null || !("error" in value)) return false;
  const { error } = value;
  return (
    typeof error === "object" &&
    error !== null &&
    typeof (error as { code?: unknown }).code === "string" &&
    typeof (error as { message?: unknown }).message === "string"
  );
}

async function toApiError(response: Response): Promise<ApiClientError> {
  const body: unknown = await response.json().catch(() => null);
  if (isApiErrorBody(body)) return new ApiClientError(response.status, body);
  return new ApiClientError(response.status, {
    error: { code: "UNKNOWN_ERROR", message: `Errore HTTP ${response.status}` },
  });
}

// Refresh "single-flight": se più richieste ricevono 401 insieme, parte un solo
// POST /auth/refresh e tutte attendono lo stesso esito. Con la rotazione dei
// refresh token, due refresh paralleli farebbero scattare la revoca della sessione.
let refreshInFlight: Promise<string | null> | null = null;

async function performRefresh(): Promise<string | null> {
  try {
    const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
      method: "POST",
      credentials: "include",
    });
    if (!response.ok) {
      useAuthStore.getState().clearSession();
      return null;
    }
    const data = (await response.json()) as RefreshResponse;
    useAuthStore.getState().setAccessToken(data.access_token);
    return data.access_token;
  } catch {
    // Rete assente: non distruggiamo la sessione, la prossima richiesta riproverà.
    return null;
  }
}

export function refreshAccessToken(): Promise<string | null> {
  refreshInFlight ??= performRefresh().finally(() => {
    refreshInFlight = null;
  });
  return refreshInFlight;
}

export interface ApiFetchOptions extends Omit<RequestInit, "body"> {
  /** Oggetto serializzato in JSON. */
  json?: unknown;
  /** Chiave di idempotenza per POST /expenses e /settlements. */
  idempotencyKey?: string;
}

/**
 * Chiama l'API v1. `path` è relativo a /api/v1 (es. "/trips").
 * Su 401 tenta un solo refresh silenzioso e ripete la richiesta.
 */
export async function apiFetch<T>(path: string, options: ApiFetchOptions = {}): Promise<T> {
  const { json, idempotencyKey, headers: initHeaders, ...init } = options;

  const send = (token: string | null): Promise<Response> => {
    const headers = new Headers(initHeaders);
    if (json !== undefined) headers.set("Content-Type", "application/json");
    if (idempotencyKey) headers.set("Idempotency-Key", idempotencyKey);
    if (token) headers.set("Authorization", `Bearer ${token}`);
    return fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers,
      body: json === undefined ? undefined : JSON.stringify(json),
      credentials: "include",
    });
  };

  let response = await send(useAuthStore.getState().accessToken);

  if (response.status === 401 && !path.startsWith("/auth/")) {
    const newToken = await refreshAccessToken();
    if (newToken) response = await send(newToken);
  }

  if (!response.ok) throw await toApiError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export interface HealthResponse {
  status: string;
  database: string;
}

/** Gli endpoint /health stanno fuori da /api/v1 e non richiedono autenticazione. */
export async function fetchReadiness(): Promise<HealthResponse> {
  const response = await fetch("/health/ready");
  // 503 è una risposta valida: il backend è vivo ma il database no.
  if (!response.ok && response.status !== 503) throw await toApiError(response);
  return (await response.json()) as HealthResponse;
}
