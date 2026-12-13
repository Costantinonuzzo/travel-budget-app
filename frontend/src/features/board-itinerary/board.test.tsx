import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { bodyOf, budgetSummary, TRIP_ID, tripDetail, tripItem } from "@/test/fixtures";
import { apiError, jsonResponse, mockApi, tokenResponse } from "@/test/mockApi";
import { renderApp, resetAuthStore } from "@/test/renderApp";

const session = { "POST /api/v1/auth/refresh": () => jsonResponse(200, tokenResponse()) };
const TRIP_URL = `/api/v1/trips/${TRIP_ID}`;
const ITEMS_URL = `${TRIP_URL}/items`;
const SIMULATE = `POST ${TRIP_URL}/budget/simulate`;
const simulation = (status: "GREEN" | "RED") =>
  jsonResponse(200, {
    item_id: "i-1",
    my_share: "30.00",
    current: budgetSummary(),
    simulated: budgetSummary({
      group_semaphore: {
        status,
        message: status === "RED" ? "Fuori budget per almeno un partecipante" : "In budget per tutti",
      },
    }),
  });

describe("Lavagna proposte", () => {
  beforeEach(() => {
    resetAuthStore();
  });

  it("raggruppa per categoria e ordina per voti", async () => {
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
      [`GET ${ITEMS_URL}`]: () =>
        jsonResponse(200, [
          tripItem({ id: "a", title: "Tram 28", category: "ACTIVITY", votes: { approve: 1, neutral: 0, oppose: 1 } }),
          tripItem({ id: "b", title: "Oceanario", category: "ACTIVITY", votes: { approve: 2, neutral: 0, oppose: 0 } }),
          tripItem({ id: "c", title: "Cena da Ramiro", category: "FOOD" }),
          tripItem({ id: "d", title: "Hotel Avenida", category: "ACCOMMODATION", status: "CONFIRMED" }),
        ]),
    });
    renderApp(`/trips/${TRIP_ID}/board`);

    const activities = (await screen.findByRole("heading", { name: "Attività (2)" })).closest("section");
    expect(activities).not.toBeNull();
    const titles = within(activities as HTMLElement)
      .getAllByRole("heading", { level: 3 })
      .map((h) => h.textContent);
    expect(titles).toEqual(["Oceanario", "Tram 28"]);
    expect(screen.getByRole("heading", { name: "Cibo (1)" })).toBeInTheDocument();
    // Le confermate non stanno in lavagna
    expect(screen.queryByText("Hotel Avenida")).not.toBeInTheDocument();
    const food = screen.getByRole("heading", { name: "Cibo (1)" }).closest("section") as HTMLElement;
    expect(within(food).getByText(/Totale/).textContent).toMatch(/90,00\s€ · ≈ 30,00\s€ a testa \(su 3\)/);
  });

  it("vota e aggiorna i contatori", async () => {
    const user = userEvent.setup();
    let sent: unknown;
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail({ my_role: "EDITOR" })),
      [`GET ${ITEMS_URL}`]: () => jsonResponse(200, [tripItem({ created_by: "u-2", created_by_name: "Giulia" })]),
      [`PUT ${ITEMS_URL}/i-1/vote`]: (init) => {
        sent = bodyOf(init);
        return jsonResponse(200, tripItem({ my_vote: "APPROVE", votes: { approve: 1, neutral: 0, oppose: 0 } }));
      },
    });
    renderApp(`/trips/${TRIP_ID}/board`);

    const approve = await screen.findByRole("button", { name: "Favorevole 0" });
    expect(approve).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByText("Da votare")).toBeInTheDocument();
    await user.click(approve);

    expect(await screen.findByRole("button", { name: "Favorevole 1" })).toHaveAttribute("aria-pressed", "true");
    expect(sent).toEqual({ vote: "APPROVE" });
    expect(screen.queryByText("Da votare")).not.toBeInTheDocument();
  });

  it("aggiunge una proposta chiedendo come si divide il costo", async () => {
    const user = userEvent.setup();
    let sent: unknown;
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
      [`GET ${ITEMS_URL}`]: () => jsonResponse(200, []),
      [`POST ${ITEMS_URL}`]: (init) => {
        sent = bodyOf(init);
        return jsonResponse(201, tripItem({ title: "Appartamento Alfama", category: "ACCOMMODATION" }));
      },
    });
    renderApp(`/trips/${TRIP_ID}/board`);

    expect(await screen.findByText("Ancora nessuna proposta")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Proponi qualcosa" }));
    await user.type(screen.getByLabelText("Titolo"), "Appartamento Alfama");
    await user.selectOptions(screen.getByLabelText("Categoria"), "ACCOMMODATION");
    await user.type(screen.getByLabelText(/Costo stimato totale/), "640,5");
    await user.type(screen.getByLabelText("Link"), "airbnb.it/rooms/123");
    await user.type(screen.getByLabelText("Inizio"), "2026-08-10T15:00");
    await user.type(screen.getByLabelText("Fine"), "2026-08-17T11:00");
    await user.click(screen.getByLabelText("Dura più giorni"));
    await user.click(screen.getByRole("button", { name: "Aggiungi proposta" }));

    expect(await screen.findByText("Scegli come si divide il costo.")).toBeInTheDocument();
    expect(sent).toBeUndefined();

    await user.click(screen.getByRole("radio", { name: /Costo totale da dividere/ }));
    await user.click(screen.getByRole("button", { name: "Aggiungi proposta" }));

    expect(await screen.findByRole("heading", { name: "Alloggi (1)" })).toBeInTheDocument();
    expect(sent).toEqual({
      title: "Appartamento Alfama",
      category: "ACCOMMODATION",
      pricing_mode: "TOTAL_SHARED",
      estimated_cost_original: "640.50",
      external_url: "https://airbnb.it/rooms/123",
      location_name: null,
      is_multi_day: true,
      start_datetime: "2026-08-10T15:00:00Z",
      end_datetime: "2026-08-17T11:00:00Z",
    });
  });

  it("rifiuta i link che non sono pagine web", async () => {
    const user = userEvent.setup();
    const { calls } = mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
      [`GET ${ITEMS_URL}`]: () => jsonResponse(200, []),
    });
    renderApp(`/trips/${TRIP_ID}/board`);

    await user.click(await screen.findByRole("button", { name: "Proponi qualcosa" }));
    await user.type(screen.getByLabelText("Titolo"), "Sorpresa");
    await user.selectOptions(screen.getByLabelText("Categoria"), "OTHER");
    await user.click(screen.getByRole("radio", { name: /Prezzo a persona/ }));
    await user.type(screen.getByLabelText("Link"), "javascript:alert(1)");
    await user.click(screen.getByRole("button", { name: "Aggiungi proposta" }));

    expect(await screen.findByText(/Inserisci un link web valido/)).toBeInTheDocument();
    expect(calls).not.toContain(`POST ${ITEMS_URL}`);
  });

  it("l'admin conferma una proposta nell'itinerario", async () => {
    const user = userEvent.setup();
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
      [`GET ${ITEMS_URL}`]: () => jsonResponse(200, [tripItem()]),
      [SIMULATE]: () => simulation("GREEN"),
      [`POST ${ITEMS_URL}/i-1/confirm`]: () => jsonResponse(200, tripItem({ status: "CONFIRMED" })),
    });
    renderApp(`/trips/${TRIP_ID}/board`);

    await user.click(await screen.findByRole("button", { name: "Conferma nell'itinerario" }));

    expect(await screen.findByText('"Cena da Ramiro" è stata aggiunta all\'itinerario.')).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Cena da Ramiro" })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "itinerario" })).toHaveAttribute("href", `/trips/${TRIP_ID}/itinerary`);
  });

  it("spiega perché una tappa fuori dalle date non si conferma", async () => {
    const user = userEvent.setup();
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
      [`GET ${ITEMS_URL}`]: () => jsonResponse(200, [tripItem()]),
      [SIMULATE]: () => simulation("GREEN"),
      [`POST ${ITEMS_URL}/i-1/confirm`]: () => apiError(409, "ITEM_OUTSIDE_TRIP_DATES"),
    });
    renderApp(`/trips/${TRIP_ID}/board`);

    await user.click(await screen.findByRole("button", { name: "Conferma nell'itinerario" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("La tappa cade fuori dalle date del viaggio");
  });

  it("un editor non conferma ed elimina solo le proprie proposte", async () => {
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail({ my_role: "EDITOR" })),
      [`GET ${ITEMS_URL}`]: () =>
        jsonResponse(200, [
          tripItem({ id: "mine", title: "Fado", category: "ACTIVITY" }),
          tripItem({
            id: "other",
            title: "Sintra",
            category: "TRANSPORT",
            created_by: "u-2",
            created_by_name: "Giulia",
          }),
        ]),
    });
    renderApp(`/trips/${TRIP_ID}/board`);

    const mine = (await screen.findByRole("heading", { name: "Fado" })).closest("li") as HTMLElement;
    const other = screen.getByRole("heading", { name: "Sintra" }).closest("li") as HTMLElement;
    expect(screen.queryByRole("button", { name: "Conferma nell'itinerario" })).not.toBeInTheDocument();
    expect(within(mine).getByRole("button", { name: "Elimina" })).toBeInTheDocument();
    expect(within(other).queryByRole("button", { name: "Elimina" })).not.toBeInTheDocument();
    expect(within(other).getByText("Proposta da Giulia")).toBeInTheDocument();
  });

  it("modifica una proposta con i valori già compilati", async () => {
    const user = userEvent.setup();
    let sent: Record<string, unknown> | undefined;
    const item = tripItem({
      start_datetime: "2026-08-11T20:30:00Z",
      external_url: "https://www.cervejariaramiro.pt/",
      estimated_cost_original: "90.50",
    });
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
      [`GET ${ITEMS_URL}`]: () => jsonResponse(200, [item]),
      [`PATCH ${ITEMS_URL}/i-1`]: (init) => {
        sent = bodyOf(init) as Record<string, unknown>;
        return jsonResponse(200, { ...item, title: "Cena di gruppo" });
      },
    });
    renderApp(`/trips/${TRIP_ID}/board`);

    await user.click(await screen.findByRole("button", { name: "Modifica" }));
    // Orario mostrato com'è, senza conversioni di fuso
    expect(screen.getByLabelText<HTMLInputElement>("Inizio").value).toBe("2026-08-11T20:30");
    expect(screen.getByLabelText<HTMLInputElement>(/Costo stimato totale/).value).toBe("90,50");
    const title = screen.getByLabelText("Titolo");
    await user.clear(title);
    await user.type(title, "Cena di gruppo");
    await user.click(screen.getByRole("button", { name: "Salva modifiche" }));

    // Il titolo è un link esterno: il nome accessibile avvisa della nuova scheda
    expect(await screen.findByRole("heading", { name: /^Cena di gruppo/ })).toBeInTheDocument();
    expect(sent).toMatchObject({
      title: "Cena di gruppo",
      estimated_cost_original: "90.50",
      start_datetime: "2026-08-11T20:30:00Z",
      external_url: "https://www.cervejariaramiro.pt/",
    });
  });

  it("un VIEWER non vede la lavagna e finisce sull'itinerario", async () => {
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail({ my_role: "VIEWER" })),
      [`GET ${ITEMS_URL}`]: () => jsonResponse(200, []),
    });
    renderApp(`/trips/${TRIP_ID}/board`);

    expect(await screen.findByText("Itinerario ancora vuoto")).toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: "Sezioni del viaggio" });
    expect(within(nav).queryByRole("link", { name: "Proposte" })).not.toBeInTheDocument();
    await waitFor(() =>
      expect(within(nav).getByRole("link", { name: "Itinerario" })).toHaveAttribute("aria-current", "page"),
    );
  });

  it("simula l'impatto di una proposta sul budget", async () => {
    const user = userEvent.setup();
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail({ my_role: "EDITOR" })),
      [`GET ${ITEMS_URL}`]: () => jsonResponse(200, [tripItem()]),
      [SIMULATE]: () => simulation("GREEN"),
    });
    renderApp(`/trips/${TRIP_ID}/board`);

    await user.click(await screen.findByRole("button", { name: "Simula impatto" }));

    const preview = await screen.findByText("Se la confermiamo");
    const box = preview.closest("div") as HTMLElement;
    expect(within(box).getByText(/Per te \+30,00\s€ · ti resterebbero 600,00\s€/)).toBeInTheDocument();
    expect(within(box).getByText("In budget per tutti")).toBeInTheDocument();
  });

  it("chiede un ok esplicito prima di confermare una proposta che porta al rosso", async () => {
    const user = userEvent.setup();
    const { calls } = mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
      [`GET ${ITEMS_URL}`]: () => jsonResponse(200, [tripItem()]),
      [SIMULATE]: () => simulation("RED"),
      [`POST ${ITEMS_URL}/i-1/confirm`]: () => jsonResponse(200, tripItem({ status: "CONFIRMED" })),
    });
    renderApp(`/trips/${TRIP_ID}/board`);

    await user.click(await screen.findByRole("button", { name: "Conferma nell'itinerario" }));

    expect(await screen.findByText(/il gruppo va fuori budget per almeno un partecipante/)).toBeInTheDocument();
    expect(calls).not.toContain(`POST ${ITEMS_URL}/i-1/confirm`);
    await user.click(screen.getByRole("button", { name: "Conferma comunque" }));

    expect(await screen.findByText('"Cena da Ramiro" è stata aggiunta all\'itinerario.')).toBeInTheDocument();
    expect(calls).toContain(`POST ${ITEMS_URL}/i-1/confirm`);
  });
});
