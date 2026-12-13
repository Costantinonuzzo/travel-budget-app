import { beforeEach, describe, expect, it, vi } from "vitest";
import { useAuthStore } from "@/stores/authStore";
import { tokenResponse } from "@/test/mockApi";
import { ApiClientError, apiFetch, refreshAccessToken } from "./client";

const urlOf = (input: RequestInfo | URL): string =>
  input instanceof Request ? input.url : input instanceof URL ? input.href : input;

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

describe("apiFetch", () => {
  beforeEach(() => {
    useAuthStore.setState({ accessToken: "scaduto", user: null, status: "authenticated" });
  });

  it("con più 401 in parallelo esegue un solo refresh e ripete le richieste", async () => {
    let refreshCalls = 0;
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = urlOf(input);
      if (url.endsWith("/auth/refresh")) {
        refreshCalls += 1;
        return new Promise<Response>((resolve) =>
          setTimeout(() => resolve(json(200, tokenResponse("nuovo"))), 10),
        );
      }
      const auth = new Headers(init?.headers).get("Authorization");
      return Promise.resolve(
        auth === "Bearer nuovo" ? json(200, { ok: url }) : json(401, { error: { code: "UNAUTHORIZED", message: "x" } }),
      );
    });
    vi.stubGlobal("fetch", fetchMock);

    const results = await Promise.all([apiFetch("/a"), apiFetch("/b"), apiFetch("/c")]);

    expect(refreshCalls).toBe(1);
    expect(results).toHaveLength(3);
    expect(useAuthStore.getState().accessToken).toBe("nuovo");
  });

  it("se il refresh fallisce pulisce la sessione e propaga il 401", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) => {
        const url = urlOf(input);
        return Promise.resolve(
          url.endsWith("/auth/refresh")
            ? json(401, { error: { code: "REFRESH_TOKEN_INVALID", message: "scaduto" } })
            : json(401, { error: { code: "UNAUTHORIZED", message: "scaduto" } }),
        );
      }),
    );

    await expect(apiFetch("/trips")).rejects.toMatchObject({ status: 401, code: "UNAUTHORIZED" });
    expect(useAuthStore.getState().accessToken).toBeNull();
    expect(useAuthStore.getState().status).toBe("anonymous");
  });

  it("se un'altra scheda ha appena ruotato il cookie, il secondo tentativo di refresh riesce", async () => {
    let attempts = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn(() => {
        attempts += 1;
        return Promise.resolve(
          attempts === 1
            ? json(401, { error: { code: "REFRESH_TOKEN_INVALID", message: "x" } })
            : json(200, tokenResponse("dalla-seconda")),
        );
      }),
    );

    await expect(refreshAccessToken()).resolves.toBe("dalla-seconda");
    expect(attempts).toBe(2);
    expect(useAuthStore.getState().status).toBe("authenticated");
  });

  it("senza rete non chiude una sessione già attiva", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("Failed to fetch"))));
    await expect(refreshAccessToken()).resolves.toBeNull();
    expect(useAuthStore.getState().status).toBe("authenticated");
  });

  it("converte il formato errori standard in ApiClientError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() =>
        Promise.resolve(
          json(409, {
            error: { code: "SPLIT_SUM_MISMATCH", message: "Non quadra", details: { expected: "200.00" } },
          }),
        ),
      ),
    );

    const error = await apiFetch("/trips/1/expenses", { method: "POST", json: {} }).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiClientError);
    expect(error).toMatchObject({ code: "SPLIT_SUM_MISMATCH", details: { expected: "200.00" } });
  });

  it("invia JSON, token e Idempotency-Key", async () => {
    useAuthStore.setState({ accessToken: "valido" });
    const fetchMock = vi.fn<typeof fetch>(() => Promise.resolve(json(201, { id: "1" })));
    vi.stubGlobal("fetch", fetchMock);

    await apiFetch("/trips/1/expenses", { method: "POST", json: { a: 1 }, idempotencyKey: "k-1" });

    const init = fetchMock.mock.calls[0]?.[1];
    const headers = new Headers(init?.headers);
    expect(headers.get("Authorization")).toBe("Bearer valido");
    expect(headers.get("Idempotency-Key")).toBe("k-1");
    expect(headers.get("Content-Type")).toBe("application/json");
    expect(init?.body).toBe('{"a":1}');
  });
});
