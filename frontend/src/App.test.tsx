import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "./App";

function renderApp() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>,
  );
}

describe("App", () => {
  it("mostra ambiente pronto quando API e database rispondono", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => Promise.resolve(Response.json({ status: "ok", database: "connected" }))),
    );
    renderApp();
    expect(await screen.findByText("Ambiente locale pronto")).toBeInTheDocument();
  });

  it("segnala il database giù quando il backend risponde 503", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() =>
        Promise.resolve(Response.json({ status: "degraded", database: "unreachable" }, { status: 503 })),
      ),
    );
    renderApp();
    expect(await screen.findByText("Database non raggiungibile")).toBeInTheDocument();
  });

  it("segnala il backend spento quando la rete fallisce", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("Failed to fetch"))));
    renderApp();
    expect(await screen.findByText("Backend non raggiungibile")).toBeInTheDocument();
  });
});
