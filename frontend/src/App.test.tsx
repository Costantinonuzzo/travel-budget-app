import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { useAuthStore } from "@/stores/authStore";
import { apiError, jsonResponse, mockApi, tokenResponse } from "@/test/mockApi";
import { renderApp, resetAuthStore } from "@/test/renderApp";

const noSession = () => apiError(401, "REFRESH_TOKEN_INVALID");
const NO_TRIPS = { "GET /api/v1/trips": () => jsonResponse(200, []) };

describe("App: sessione e autenticazione", () => {
  beforeEach(() => {
    resetAuthStore();
  });

  it("senza sessione valida porta alla pagina di accesso", async () => {
    mockApi({ "POST /api/v1/auth/refresh": noSession, ...NO_TRIPS });
    renderApp("/");
    expect(await screen.findByRole("heading", { name: "Accedi" })).toBeInTheDocument();
    expect(useAuthStore.getState().status).toBe("anonymous");
  });

  it("ripristina la sessione dal cookie dopo un ricaricamento", async () => {
    mockApi({ "POST /api/v1/auth/refresh": () => jsonResponse(200, tokenResponse()), ...NO_TRIPS });
    renderApp("/");
    expect(await screen.findByRole("heading", { name: "I tuoi viaggi" })).toBeInTheDocument();
    expect(useAuthStore.getState().accessToken).toBe("access-1");
  });

  it("accede con email e password e mostra la home", async () => {
    const user = userEvent.setup();
    const { calls } = mockApi({
      ...NO_TRIPS,
      "POST /api/v1/auth/refresh": noSession,
      "POST /api/v1/auth/login": () => jsonResponse(200, tokenResponse()),
    });
    renderApp("/login");

    await user.type(await screen.findByLabelText("Email"), "marco@example.com");
    await user.type(screen.getByLabelText("Password"), "viaggio-a-lisbona");
    await user.click(screen.getByRole("button", { name: "Accedi" }));

    expect(await screen.findByRole("heading", { name: "I tuoi viaggi" })).toBeInTheDocument();
    expect(calls).toContain("POST /api/v1/auth/login");
  });

  it("mostra un messaggio chiaro con credenziali errate", async () => {
    const user = userEvent.setup();
    mockApi({
      ...NO_TRIPS,
      "POST /api/v1/auth/refresh": noSession,
      "POST /api/v1/auth/login": () => apiError(401, "INVALID_CREDENTIALS", "Email o password non corretti."),
    });
    renderApp("/login");

    await user.type(await screen.findByLabelText("Email"), "marco@example.com");
    await user.type(screen.getByLabelText("Password"), "sbagliata");
    await user.click(screen.getByRole("button", { name: "Accedi" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Email o password non corretti.");
  });

  it("in registrazione valida la password prima di chiamare il server", async () => {
    const user = userEvent.setup();
    const { calls } = mockApi({ "POST /api/v1/auth/refresh": noSession, ...NO_TRIPS });
    renderApp("/register");

    await user.type(await screen.findByLabelText("Nome visualizzato"), "Marco");
    await user.type(screen.getByLabelText("Email"), "marco@example.com");
    await user.type(screen.getByLabelText("Password"), "corta");
    await user.type(screen.getByLabelText("Conferma password"), "diversa");
    await user.click(screen.getByRole("button", { name: "Crea account" }));

    expect(await screen.findByText("Almeno 10 caratteri.")).toBeInTheDocument();
    expect(screen.getByText("Le due password non coincidono.")).toBeInTheDocument();
    expect(calls).not.toContain("POST /api/v1/auth/register");
  });

  it("mostra sotto il campo l'errore di password del server", async () => {
    const user = userEvent.setup();
    mockApi({
      ...NO_TRIPS,
      "POST /api/v1/auth/refresh": noSession,
      "POST /api/v1/auth/register": () =>
        apiError(422, "VALIDATION_ERROR", "I dati inviati non rispettano lo schema atteso.", {
          fields: [
            {
              loc: ["body", "password"],
              msg: "Value error, Questa password è tra le più usate: scegline una meno prevedibile.",
              type: "value_error",
            },
          ],
        }),
    });
    renderApp("/register");

    await user.type(await screen.findByLabelText("Nome visualizzato"), "Marco");
    await user.type(screen.getByLabelText("Email"), "marco@example.com");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.type(screen.getByLabelText("Conferma password"), "password123");
    await user.click(screen.getByRole("button", { name: "Crea account" }));

    expect(
      await screen.findByText("Questa password è tra le più usate: scegline una meno prevedibile."),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toHaveAttribute("aria-invalid", "true");
  });

  it("dopo la registrazione entra direttamente nell'app", async () => {
    const user = userEvent.setup();
    mockApi({
      ...NO_TRIPS,
      "POST /api/v1/auth/refresh": noSession,
      "POST /api/v1/auth/register": () => jsonResponse(201, tokenResponse()),
    });
    renderApp("/register");

    await user.type(await screen.findByLabelText("Nome visualizzato"), "Marco");
    await user.type(screen.getByLabelText("Email"), "marco@example.com");
    await user.type(screen.getByLabelText("Password"), "tre gatti a Lisbona");
    await user.type(screen.getByLabelText("Conferma password"), "tre gatti a Lisbona");
    await user.click(screen.getByRole("button", { name: "Crea account" }));

    expect(await screen.findByRole("heading", { name: "I tuoi viaggi" })).toBeInTheDocument();
  });

  it("esce e torna alla pagina di accesso", async () => {
    const user = userEvent.setup();
    const { calls } = mockApi({
      ...NO_TRIPS,
      "POST /api/v1/auth/refresh": () => jsonResponse(200, tokenResponse()),
      "POST /api/v1/auth/logout": () => new Response(null, { status: 204 }),
    });
    renderApp("/");

    await user.click(await screen.findByRole("button", { name: "Esci" }));

    expect(await screen.findByRole("heading", { name: "Accedi" })).toBeInTheDocument();
    expect(calls).toContain("POST /api/v1/auth/logout");
    await waitFor(() => expect(useAuthStore.getState().accessToken).toBeNull());
  });

  it("chi è già autenticato non vede la pagina di accesso", async () => {
    mockApi({ "POST /api/v1/auth/refresh": () => jsonResponse(200, tokenResponse()), ...NO_TRIPS });
    renderApp("/login");
    expect(await screen.findByRole("heading", { name: "I tuoi viaggi" })).toBeInTheDocument();
  });
});
