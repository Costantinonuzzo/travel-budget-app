import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { budgetSummary, member, TRIP_ID, tripDetail } from "@/test/fixtures";
import { jsonResponse, mockApi, tokenResponse } from "@/test/mockApi";
import { renderApp, resetAuthStore } from "@/test/renderApp";
import { useTripUiStore } from "@/stores/tripUiStore";

const session = { "POST /api/v1/auth/refresh": () => jsonResponse(200, tokenResponse()) };
const TRIP_URL = `/api/v1/trips/${TRIP_ID}`;
const BUDGET = `GET ${TRIP_URL}/budget/summary`;
const overview = {
  [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
  [`GET ${TRIP_URL}/members`]: () => jsonResponse(200, [member()]),
};

describe("Budget e semaforo", () => {
  beforeEach(() => {
    resetAuthStore();
    useTripUiStore.setState({ budgetScope: "CONFIRMED" });
  });

  it("mostra semaforo, speso, pianificato e residuo", async () => {
    const user = userEvent.setup();
    mockApi({
      ...session,
      ...overview,
      [BUDGET]: () =>
        jsonResponse(
          200,
          budgetSummary({
            group_semaphore: {
              status: "YELLOW",
              message: "Vicino al limite per almeno un partecipante",
              members_in_scope: 3,
              members_with_budget: 2,
            },
          }),
        ),
    });
    renderApp(`/trips/${TRIP_ID}`);

    const budget = await screen.findByRole("region", { name: "Budget" });
    expect(await within(budget).findByText("Vicino al limite per almeno un partecipante")).toBeInTheDocument();
    expect(within(budget).getByText("Semaforo Giallo:")).toBeInTheDocument();
    expect(within(budget).getByText(/Calcolato su 2 di 3 partecipanti/)).toBeInTheDocument();
    expect(within(budget).getByText("Ti restano").nextSibling?.textContent).toMatch(/600,00\s€/);
    expect(within(budget).getByRole("img").getAttribute("aria-label")).toMatch(/Usato 300,00\s€ su 900,00\s€/);

    await user.click(within(budget).getByRole("button", { name: "Dettaglio per categoria" }));
    const row = within(budget).getByRole("rowheader", { name: "Alloggi" }).closest("tr") as HTMLElement;
    expect(row.textContent).toMatch(/Alloggi0,00\s€300,00\s€/);
  });

  it("evidenzia lo sforamento", async () => {
    mockApi({
      ...session,
      ...overview,
      [BUDGET]: () =>
        jsonResponse(
          200,
          budgetSummary({
            personal: { planned: "950.00", remaining: "-50.00", utilization_pct: 105.56 },
            group_semaphore: { status: "RED", message: "Fuori budget per almeno un partecipante" },
          }),
        ),
    });
    renderApp(`/trips/${TRIP_ID}`);

    const label = await screen.findByText("Oltre il budget");
    expect(label.nextSibling?.textContent).toMatch(/50,00\s€/);
  });

  it("senza budget personale invita a indicarlo", async () => {
    mockApi({
      ...session,
      ...overview,
      [BUDGET]: () =>
        jsonResponse(200, budgetSummary({ personal: { budget_limit: null, remaining: null, utilization_pct: null } })),
    });
    renderApp(`/trips/${TRIP_ID}`);

    expect(await screen.findByRole("link", { name: "Indica il tuo budget" })).toHaveAttribute(
      "href",
      `/trips/${TRIP_ID}`,
    );
    expect(screen.getByText(/Pianificato per te:/).textContent).toMatch(/300,00\s€/);
  });

  it("ricalcola includendo gli in forse", async () => {
    const user = userEvent.setup();
    const { fetchMock } = mockApi({
      ...session,
      ...overview,
      [BUDGET]: () => jsonResponse(200, budgetSummary({ maybe_count: 1 })),
    });
    renderApp(`/trips/${TRIP_ID}`);

    const all = await screen.findByRole("button", { name: "Anche in forse (3)" });
    expect(screen.getByRole("button", { name: "Solo confermati (2)" })).toHaveAttribute("aria-pressed", "true");
    await user.click(all);

    await waitFor(() =>
      expect(
        fetchMock.mock.calls.some(([url]) => typeof url === "string" && url.includes("/budget/summary?scope=ALL")),
      ).toBe(true),
    );
    expect(all).toHaveAttribute("aria-pressed", "true");
  });

  it("un VIEWER non vede il budget", async () => {
    const { calls } = mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail({ my_role: "VIEWER" })),
    });
    renderApp(`/trips/${TRIP_ID}`);

    expect(await screen.findByText("Accesso in sola lettura")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Budget" })).not.toBeInTheDocument();
    expect(calls).not.toContain(BUDGET);
  });
});
