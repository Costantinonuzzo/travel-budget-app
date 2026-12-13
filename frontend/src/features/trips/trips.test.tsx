import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { bodyOf, GIULIA, INVITE_CODE, member, TRIP_ID, tripDetail, tripSummary } from "@/test/fixtures";
import { apiError, jsonResponse, mockApi, tokenResponse } from "@/test/mockApi";
import { renderApp, resetAuthStore } from "@/test/renderApp";

const session = { "POST /api/v1/auth/refresh": () => jsonResponse(200, tokenResponse()) };
const TRIP_URL = `/api/v1/trips/${TRIP_ID}`;

describe("Viaggi", () => {
  beforeEach(() => {
    resetAuthStore();
  });

  it("senza viaggi mostra come iniziare", async () => {
    mockApi({ ...session, "GET /api/v1/trips": () => jsonResponse(200, []) });
    renderApp("/trips");

    expect(await screen.findByText("Nessun viaggio, per ora")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Crea il primo viaggio" })).toHaveAttribute("href", "/trips/new");
  });

  it("elenca i viaggi con ruolo e partecipanti", async () => {
    mockApi({
      ...session,
      "GET /api/v1/trips": () =>
        jsonResponse(200, [tripSummary(), tripSummary({ id: "t-2", title: "Tokyo", my_role: "EDITOR", member_count: 1 })]),
    });
    renderApp("/");

    const lisbona = await screen.findByRole("link", { name: /Lisbona 2026/ });
    expect(lisbona).toHaveAttribute("href", `/trips/${TRIP_ID}`);
    expect(within(lisbona).getByText("Admin")).toBeInTheDocument();
    const tokyo = screen.getByRole("link", { name: /Tokyo/ });
    expect(within(tokyo).getByText(/1 partecipante/)).toBeInTheDocument();
    expect(within(tokyo).getByText("Editor")).toBeInTheDocument();
  });

  it("crea un viaggio e apre la sua pagina con il link di invito", async () => {
    const user = userEvent.setup();
    let sent: unknown;
    mockApi({
      ...session,
      "GET /api/v1/trips": () => jsonResponse(200, []),
      "POST /api/v1/trips": (init) => {
        sent = bodyOf(init);
        return jsonResponse(201, tripDetail({ member_count: 1 }));
      },
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail({ member_count: 1 })),
      [`GET ${TRIP_URL}/members`]: () => jsonResponse(200, [member()]),
    });
    renderApp("/trips/new");

    await user.type(await screen.findByLabelText("Nome del viaggio"), "Lisbona 2026");
    await user.selectOptions(screen.getByLabelText("Valuta del viaggio"), "CHF");
    await user.type(screen.getByLabelText("Il tuo budget massimo (facoltativo)"), "850,5");
    await user.click(screen.getByRole("button", { name: "Crea viaggio" }));

    expect(await screen.findByRole("heading", { name: "Lisbona 2026" })).toBeInTheDocument();
    expect(sent).toEqual({
      title: "Lisbona 2026",
      destination: null,
      start_date: null,
      end_date: null,
      base_currency: "CHF",
      budget_visibility: "PRIVATE",
      personal_budget_limit: "850.50",
    });
    expect(screen.getByLabelText<HTMLInputElement>("Link di invito").value).toBe(
      `${window.location.origin}/invites/${INVITE_CODE}`,
    );
  });

  it("controlla date e budget prima di creare il viaggio", async () => {
    const user = userEvent.setup();
    const { calls } = mockApi({ ...session });
    renderApp("/trips/new");

    await user.type(await screen.findByLabelText("Nome del viaggio"), "Porto");
    await user.type(screen.getByLabelText("Dal"), "2026-08-10");
    await user.type(screen.getByLabelText("Al"), "2026-08-01");
    await user.type(screen.getByLabelText("Il tuo budget massimo (facoltativo)"), "10,555");
    await user.click(screen.getByRole("button", { name: "Crea viaggio" }));

    expect(await screen.findByText("La data di fine non può precedere quella di inizio.")).toBeInTheDocument();
    expect(screen.getByText("Inserisci un importo valido, ad esempio 850 o 850,50.")).toBeInTheDocument();
    expect(calls).not.toContain("POST /api/v1/trips");
  });

  it("l'admin copia e rigenera il link di invito", async () => {
    const user = userEvent.setup();
    const { calls } = mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
      [`GET ${TRIP_URL}/members`]: () => jsonResponse(200, [member(), GIULIA]),
      [`POST ${TRIP_URL}/invite/regenerate`]: () =>
        jsonResponse(200, { invite_code: "nuovo-codice", invite_expires_at: "2099-12-30T10:00:00Z" }),
    });
    renderApp(`/trips/${TRIP_ID}`);

    await user.click(await screen.findByRole("button", { name: "Copia link" }));
    expect(await screen.findByText(/Link copiato/)).toBeInTheDocument();
    expect(await navigator.clipboard.readText()).toBe(`${window.location.origin}/invites/${INVITE_CODE}`);

    await user.click(screen.getByRole("button", { name: "Genera un nuovo link" }));
    expect(calls).not.toContain(`POST ${TRIP_URL}/invite/regenerate`); // serve la conferma
    await user.click(screen.getByRole("button", { name: "Sì, genera un nuovo link" }));

    expect(await screen.findByText(/Il link precedente non funziona più/)).toBeInTheDocument();
    expect(screen.getByLabelText<HTMLInputElement>("Link di invito").value).toMatch(/\/invites\/nuovo-codice$/);
  });

  it("un editor non vede invito e impostazioni, e vede solo il proprio budget", async () => {
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail({ my_role: "EDITOR" })),
      [`GET ${TRIP_URL}/members`]: () =>
        jsonResponse(200, [member({ user_id: "u-9", display_name: "Luca", personal_budget_limit: null }), member({ role: "EDITOR" })]),
    });
    renderApp(`/trips/${TRIP_ID}`);

    expect(await screen.findByText("(tu)")).toBeInTheDocument();
    expect(screen.queryByLabelText("Link di invito")).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Impostazioni del viaggio" })).not.toBeInTheDocument();
    expect(screen.getByText(/budget 900,00 €/)).toBeInTheDocument();
    expect(screen.getByText("I budget degli altri sono privati: ognuno vede solo il proprio.")).toBeInTheDocument();
  });

  it("aggiorna stato di partecipazione e budget personale", async () => {
    const user = userEvent.setup();
    let sent: unknown;
    mockApi({
      ...session,
      "GET /api/v1/trips": () => jsonResponse(200, []),
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail({ my_role: "EDITOR" })),
      [`GET ${TRIP_URL}/members`]: () => jsonResponse(200, [member({ role: "EDITOR" })]),
      [`PATCH ${TRIP_URL}/members/me`]: (init) => {
        sent = bodyOf(init);
        return jsonResponse(200, member({ role: "EDITOR", participation_status: "MAYBE", personal_budget_limit: "750.00" }));
      },
    });
    renderApp(`/trips/${TRIP_ID}`);

    await user.click(await screen.findByRole("radio", { name: /In forse/ }));
    const budget = screen.getByLabelText("Il tuo budget massimo");
    await user.clear(budget);
    await user.type(budget, "750");
    await user.click(screen.getByRole("button", { name: "Salva" }));

    expect(await screen.findByText("Modifiche salvate.")).toBeInTheDocument();
    expect(sent).toEqual({ participation_status: "MAYBE", personal_budget_limit: "750.00" });
  });

  it("l'admin cambia il ruolo di un membro", async () => {
    const user = userEvent.setup();
    let sent: unknown;
    const { calls } = mockApi({
      ...session,
      "GET /api/v1/trips": () => jsonResponse(200, []),
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
      [`GET ${TRIP_URL}/members`]: () => jsonResponse(200, [member(), GIULIA]),
      [`PATCH ${TRIP_URL}/members/u-2`]: (init) => {
        sent = bodyOf(init);
        return jsonResponse(200, { ...GIULIA, role: "VIEWER" });
      },
    });
    renderApp(`/trips/${TRIP_ID}`);

    await user.selectOptions(await screen.findByLabelText("Ruolo di Giulia"), "VIEWER");

    await waitFor(() => expect(sent).toEqual({ role: "VIEWER" }));
    await waitFor(() => expect(calls.filter((c) => c === `GET ${TRIP_URL}/members`).length).toBeGreaterThan(1));
  });

  it("spiega perché l'ultimo admin non può uscire", async () => {
    const user = userEvent.setup();
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
      [`GET ${TRIP_URL}/members`]: () => jsonResponse(200, [member(), GIULIA]),
      [`POST ${TRIP_URL}/members/me/leave`]: () =>
        apiError(409, "LAST_ADMIN", "Sei l'unico admin: nomina un altro admin prima di uscire."),
    });
    renderApp(`/trips/${TRIP_ID}`);

    await user.click(await screen.findByRole("button", { name: "Esci dal viaggio" }));
    await user.click(screen.getByRole("button", { name: "Sì, esci" }));

    expect(await screen.findByText("Sei l'unico admin: nomina un altro admin prima di uscire.")).toBeInTheDocument();
  });

  it("elimina il viaggio dopo la conferma e torna all'elenco", async () => {
    const user = userEvent.setup();
    const { calls } = mockApi({
      ...session,
      "GET /api/v1/trips": () => jsonResponse(200, []),
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
      [`GET ${TRIP_URL}/members`]: () => jsonResponse(200, [member()]),
      [`DELETE ${TRIP_URL}`]: () => new Response(null, { status: 204 }),
    });
    renderApp(`/trips/${TRIP_ID}`);

    await user.click(await screen.findByRole("button", { name: "Elimina viaggio" }));
    await user.click(screen.getByRole("button", { name: "Elimina definitivamente" }));

    expect(await screen.findByText("Nessun viaggio, per ora")).toBeInTheDocument();
    expect(calls).toContain(`DELETE ${TRIP_URL}`);
  });

  it("un viaggio inesistente o altrui mostra un messaggio chiaro", async () => {
    mockApi({ ...session, [`GET ${TRIP_URL}`]: () => apiError(404, "RESOURCE_NOT_FOUND", "Viaggio non trovato.") });
    renderApp(`/trips/${TRIP_ID}`);

    expect(await screen.findByRole("alert")).toHaveTextContent("Viaggio non trovato, oppure non fai parte del gruppo.");
  });
});
