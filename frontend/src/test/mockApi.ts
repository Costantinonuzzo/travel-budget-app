import { vi } from "vitest";

export type Handler = (init: RequestInit | undefined) => Response | Promise<Response>;

export const jsonResponse = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

export const apiError = (status: number, code: string, message = code, details: Record<string, unknown> = {}) =>
  jsonResponse(status, { error: { code, message, details } });

export const USER = {
  id: "u-1",
  email: "marco@example.com",
  display_name: "Marco",
  preferred_currency: "EUR",
};

export const tokenResponse = (token = "access-1", user = USER) => ({
  access_token: token,
  token_type: "bearer",
  expires_in: 1800,
  user,
});

/**
 * Sostituisce fetch con un piccolo router: chiavi "METODO /percorso".
 * /health/ready risponde ok se non specificato. Richieste non previste falliscono il test.
 */
export function mockApi(routes: Record<string, Handler>) {
  const calls: string[] = [];
  const fetchMock = vi.fn<typeof fetch>((input, init) => {
    const url = input instanceof Request ? input.url : input instanceof URL ? input.href : input;
    const path = new URL(url, "http://localhost").pathname;
    const key = `${(init?.method ?? "GET").toUpperCase()} ${path}`;
    calls.push(key);
    const handler =
      routes[key] ?? (key === "GET /health/ready" ? () => jsonResponse(200, { status: "ok", database: "connected" }) : undefined);
    if (!handler) return Promise.reject(new Error(`Richiesta non prevista nel test: ${key}`));
    return Promise.resolve(handler(init));
  });
  vi.stubGlobal("fetch", fetchMock);
  return { fetchMock, calls };
}
