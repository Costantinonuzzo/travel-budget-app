import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { bodyOf, budgetSummary, expense, GIULIA, member, TRIP_ID, tripDetail, tripItem } from "@/test/fixtures";
import { apiError, jsonResponse, mockApi, tokenResponse } from "@/test/mockApi";
import { renderApp, resetAuthStore } from "@/test/renderApp";

const session = { "POST /api/v1/auth/refresh": () => jsonResponse(200, tokenResponse()) };
const TRIP_URL = `/api/v1/trips/${TRIP_ID}`;
const EXPENSES_URL = `${TRIP_URL}/expenses`;
const LUCA = member({ user_id: "u-3", display_name: "Luca", role: "EDITOR", personal_budget_limit: null });
const FLAT = tripItem({
  id: "flat",
  title: "Appartamento Alfama",
  category: "ACCOMMODATION",
  status: "CONFIRMED",
  estimated_cost_original: "800.00",
  paid_amount_base: "200.00",
  payment_status: "DEPOSIT",
});

function routes(expenses = [expense()], extra: Record<string, Parameters<typeof mockApi>[0][string]> = {}) {
  return {
    ...session,
    [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
    [`GET ${TRIP_URL}/budget/summary`]: () => jsonResponse(200, budgetSummary()),
    [`GET ${TRIP_URL}/members`]: () => jsonResponse(200, [member(), GIULIA, LUCA]),
    [`GET ${TRIP_URL}/items`]: () => jsonResponse(200, [FLAT]),
    [`GET ${EXPENSES_URL}`]: () => jsonResponse(200, expenses),
    ...extra,
  };
}

describe("Spese", () => {
  beforeEach(() => {
    resetAuthStore();
  });

  it("elenca le spese con chi ha pagato e la propria quota", async () => {
    const user = userEvent.setup();
    mockApi(
      routes([
        expense(),
        expense({
          id: "e-2",
          description: "Acconto appartamento",
          category: "ACCOMMODATION",
          amount_base: "200.00",
          linked_item_id: "flat",
          linked_item_title: "Appartamento Alfama",
          is_deposit: true,
          payers: [{ user_id: "u-3", display_name: "Luca", amount_paid_base: "200.00" }],
          my_share: "100.00",
          created_by: "u-3",
        }),
      ]),
    );
    renderApp(`/trips/${TRIP_ID}/expenses`);

    const list = await screen.findByRole("heading", { name: "Spese del gruppo (2)" });
    const card = list.closest("section") as HTMLElement;
    expect(card.textContent).toMatch(/Totale 290,00\s€ · La tua quota 145,00\s€/);
    const deposit = within(card).getByText("Acconto appartamento").closest("li") as HTMLElement;
    expect(within(deposit).getByText("Acconto · Appartamento Alfama")).toBeInTheDocument();
    expect(deposit.textContent).toContain("Pagato da Luca");
    expect(within(card).getByText("Cena al Time Out Market").closest("li")?.textContent).toContain("Pagato da te");

    await user.selectOptions(within(card).getByLabelText("Filtra per chi ha pagato"), "Luca");
    expect(within(card).queryByText("Cena al Time Out Market")).not.toBeInTheDocument();
    expect(within(card).getByText("Acconto appartamento")).toBeInTheDocument();
  });

  it("registra una spesa divisa in parti uguali con la chiave di idempotenza", async () => {
    const user = userEvent.setup();
    let sent: { body: unknown; key: string | null } | null = null;
    mockApi(
      routes([], {
        [`POST ${EXPENSES_URL}`]: (init) => {
          sent = { body: bodyOf(init), key: new Headers(init?.headers).get("Idempotency-Key") };
          return jsonResponse(201, expense({ description: "Taxi", my_share: "21.00" }));
        },
      }),
    );
    renderApp(`/trips/${TRIP_ID}/expenses`);

    await user.click(await screen.findByRole("button", { name: "Aggiungi spesa" }));
    await user.type(screen.getByLabelText("Importo (EUR)"), "42");
    await user.clear(screen.getByLabelText("Data"));
    await user.type(screen.getByLabelText("Data"), "2026-08-10");
    await user.type(screen.getByLabelText("Descrizione"), "Taxi");
    await user.selectOptions(screen.getByLabelText("Categoria"), "Trasporti");
    // Giulia è in forse: la divisione tra tutti riguarda Marco e Luca
    expect(screen.getByText("Tra tutti i confermati: Marco, Luca.")).toBeInTheDocument();
    expect(screen.getByText(/Tra 2 confermati: circa 21,00\s€ a testa/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Salva spesa" }));

    await waitFor(() => expect(sent).not.toBeNull());
    expect(sent!.key).toMatch(/^[0-9a-f-]{36}$/);
    expect(sent!.body).toEqual({
      description: "Taxi",
      category: "TRANSPORT",
      expense_date: "2026-08-10T12:00:00Z",
      amount_original: "42.00",
      split_mode: "EQUAL",
      payers: [{ user_id: "u-1", amount_paid_base: "42.00" }],
      linked_item_id: null,
      is_deposit: false,
    });
    expect(await screen.findByText(/Spesa "Taxi" registrata/)).toBeInTheDocument();
  });

  it("salva solo quando gli importi esatti quadrano", async () => {
    const user = userEvent.setup();
    mockApi(routes([]));
    renderApp(`/trips/${TRIP_ID}/expenses`);

    await user.click(await screen.findByRole("button", { name: "Aggiungi spesa" }));
    await user.type(screen.getByLabelText("Importo (EUR)"), "90");
    await user.click(screen.getByRole("radio", { name: "Importi esatti" }));
    await user.type(screen.getByLabelText("Quota di Marco"), "50");
    await user.type(screen.getByLabelText("Quota di Luca"), "30");

    const save = screen.getByRole("button", { name: "Salva spesa" });
    expect(screen.getByText(/Restano da assegnare 10,00\s€/)).toBeInTheDocument();
    expect(save).toBeDisabled();

    await user.type(screen.getByLabelText("Quota di Giulia"), "10");
    expect(screen.getByText("✓ Le quote coincidono con il totale.")).toBeInTheDocument();
    expect(save).toBeEnabled();
  });

  it("mostra gli errori di quadratura del server", async () => {
    const user = userEvent.setup();
    mockApi(
      routes([], {
        [`POST ${EXPENSES_URL}`]: () => apiError(409, "PAYERS_SUM_MISMATCH", "msg"),
      }),
    );
    renderApp(`/trips/${TRIP_ID}/expenses`);

    await user.click(await screen.findByRole("button", { name: "Aggiungi spesa" }));
    await user.type(screen.getByLabelText("Importo (EUR)"), "10");
    await user.type(screen.getByLabelText("Descrizione"), "Caffè");
    await user.selectOptions(screen.getByLabelText("Categoria"), "Cibo");
    await user.click(screen.getByRole("button", { name: "Salva spesa" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("La somma di chi ha pagato non coincide con il totale.");
  });

  it("dall'itinerario apre il form collegato alla tappa", async () => {
    const user = userEvent.setup();
    let sent: unknown = null;
    mockApi(
      routes([], {
        [`POST ${EXPENSES_URL}`]: (init) => {
          sent = bodyOf(init);
          return jsonResponse(201, expense({ description: "Appartamento Alfama" }));
        },
      }),
    );
    renderApp(`/trips/${TRIP_ID}/expenses?item=flat`);

    expect(await screen.findByLabelText("Descrizione")).toHaveValue("Appartamento Alfama");
    expect(screen.getByLabelText("Importo (EUR)")).toHaveValue("600,00");
    expect(screen.getByLabelText("Collega a una tappa")).toHaveValue("flat");
    await user.click(screen.getByRole("button", { name: "Salva spesa" }));

    await waitFor(() =>
      expect(sent).toMatchObject({ linked_item_id: "flat", amount_original: "600.00", is_deposit: false }),
    );
  });

  it("chi si è ritirato vede le spese ma non ne aggiunge", async () => {
    mockApi({
      ...routes(),
      [`GET ${TRIP_URL}`]: () =>
        jsonResponse(200, tripDetail({ my_role: "EDITOR", my_participation_status: "WITHDRAWN_OPEN_BALANCE" })),
    });
    renderApp(`/trips/${TRIP_ID}/expenses`);

    expect(await screen.findByText("Spese in sola consultazione")).toBeInTheDocument();
    expect(await screen.findByText("Cena al Time Out Market")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Aggiungi spesa" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Modifica" })).not.toBeInTheDocument();
  });
});
