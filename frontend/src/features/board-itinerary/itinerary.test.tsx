import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { bodyOf, TRIP_ID, tripDetail, tripItem, viewerItem } from "@/test/fixtures";
import { jsonResponse, mockApi, tokenResponse } from "@/test/mockApi";
import { renderApp, resetAuthStore } from "@/test/renderApp";

const session = { "POST /api/v1/auth/refresh": () => jsonResponse(200, tokenResponse()) };
const TRIP_URL = `/api/v1/trips/${TRIP_ID}`;
const ITEMS_URL = `${TRIP_URL}/items`;

// Viaggio dal 10 al 17 agosto (fixture tripDetail)
const HOTEL = tripItem({
  id: "hotel",
  title: "Hotel Avenida",
  category: "ACCOMMODATION",
  status: "CONFIRMED",
  is_multi_day: true,
  start_datetime: "2026-08-10T15:00:00Z",
  end_datetime: "2026-08-12T11:00:00Z",
});
const DINNER = tripItem({
  id: "dinner",
  title: "Cena da Ramiro",
  status: "CONFIRMED",
  start_datetime: "2026-08-11T20:30:00Z",
});
const TRAM = tripItem({
  id: "tram",
  title: "Tram 28",
  category: "ACTIVITY",
  status: "CONFIRMED",
  start_datetime: "2026-08-11T09:15:00Z",
});
const SOUVENIR = tripItem({ id: "souvenir", title: "Souvenir", category: "OTHER", status: "CONFIRMED" });

describe("Itinerario", () => {
  beforeEach(() => {
    resetAuthStore();
  });

  it("mostra le tappe per giorno con l'ora della destinazione", async () => {
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
      [`GET ${ITEMS_URL}`]: () =>
        jsonResponse(200, [DINNER, HOTEL, TRAM, SOUVENIR, tripItem({ id: "p", title: "Ancora da votare" })]),
    });
    renderApp(`/trips/${TRIP_ID}/itinerary`);

    const day2 = (await screen.findByRole("heading", { name: "Giorno 2 · martedì 11 agosto" })).closest(
      "section",
    ) as HTMLElement;
    const stops = within(day2)
      .getAllByRole("listitem")
      .map((li) => li.textContent ?? "");
    // L'alloggio compare come badge in ogni giorno che copre, poi le tappe in ordine di orario
    expect(stops[0]).toContain("Alloggi: Hotel Avenida");
    expect(stops[1]).toMatch(/^09:15Tram 28/);
    expect(stops[2]).toMatch(/^20:30Cena da Ramiro/);
    expect(screen.getByRole("heading", { name: "Giorno 1 · lunedì 10 agosto" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Giorno 3 · mercoledì 12 agosto" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Senza data" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Souvenir" })).toBeInTheDocument();
    expect(screen.queryByText("Ancora da votare")).not.toBeInTheDocument();
  });

  it("toglie la propria partecipazione a una tappa", async () => {
    const user = userEvent.setup();
    let sent: unknown;
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail({ my_role: "EDITOR" })),
      [`GET ${ITEMS_URL}`]: () => jsonResponse(200, [DINNER]),
      [`PUT ${ITEMS_URL}/dinner/participation`]: (init) => {
        sent = bodyOf(init);
        return jsonResponse(200, {
          ...DINNER,
          my_participation: false,
          participants_count: 2,
          share_per_person: "45.00",
        });
      },
    });
    renderApp(`/trips/${TRIP_ID}/itinerary`);

    const checkbox = await screen.findByRole("checkbox", { name: "Partecipo" });
    expect(checkbox).toBeChecked();
    await user.click(checkbox);

    expect(await screen.findByText(/45,00/)).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "Partecipo" })).not.toBeChecked();
    expect(sent).toEqual({ is_participating: false });
    // Un editor non modifica né elimina le tappe confermate
    expect(screen.queryByRole("button", { name: "Modifica" })).not.toBeInTheDocument();
  });

  it("segnala le tappe da riprogrammare e l'admin le riconferma", async () => {
    const user = userEvent.setup();
    const moved = tripItem({
      id: "late",
      title: "Fado",
      category: "ACTIVITY",
      status: "NEEDS_RESCHEDULE",
      start_datetime: "2026-08-18T21:00:00Z",
    });
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
      [`GET ${ITEMS_URL}`]: () => jsonResponse(200, [moved]),
      [`POST ${ITEMS_URL}/late/confirm`]: () =>
        jsonResponse(200, { ...moved, status: "CONFIRMED", start_datetime: "2026-08-16T21:00:00Z" }),
    });
    renderApp(`/trips/${TRIP_ID}/itinerary`);

    expect(await screen.findByRole("heading", { name: "1 tappa da riprogrammare" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Riconferma" }));

    expect(await screen.findByRole("heading", { name: "Giorno 7 · domenica 16 agosto" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "1 tappa da riprogrammare" })).not.toBeInTheDocument();
  });

  it("un VIEWER vede le tappe senza costi né partecipazione", async () => {
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail({ my_role: "VIEWER" })),
      [`GET ${ITEMS_URL}`]: () =>
        jsonResponse(200, [
          viewerItem({ title: "Cena da Ramiro", status: "CONFIRMED", start_datetime: "2026-08-11T20:30:00Z" }),
        ]),
    });
    renderApp(`/trips/${TRIP_ID}/itinerary`);

    expect(await screen.findByRole("heading", { name: "Cena da Ramiro" })).toBeInTheDocument();
    expect(screen.queryByText(/€/)).not.toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: "Partecipo" })).not.toBeInTheDocument();
  });

  it("mostra lo stato dei pagamenti e porta al form della spesa", async () => {
    mockApi({
      ...session,
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
      [`GET ${ITEMS_URL}`]: () =>
        jsonResponse(200, [
          { ...HOTEL, paid_amount_base: "200.00", payment_status: "DEPOSIT" },
          { ...DINNER, paid_amount_base: "95.00", payment_status: "PAID" },
          TRAM,
        ]),
    });
    renderApp(`/trips/${TRIP_ID}/itinerary`);

    const dinner = (await screen.findAllByRole("heading", { name: "Cena da Ramiro" }))[0]!.closest("li") as HTMLElement;
    expect(within(dinner).getByText(/Pagata · 95,00\s€/)).toBeInTheDocument();
    expect(within(dinner).queryByRole("link", { name: /Registra/ })).not.toBeInTheDocument();
    const tram = screen.getByRole("heading", { name: "Tram 28" }).closest("li") as HTMLElement;
    expect(within(tram).getByRole("link", { name: "Registra pagamento" })).toHaveAttribute(
      "href",
      `/trips/${TRIP_ID}/expenses?item=tram`,
    );
    const hotel = screen.getAllByRole("heading", { name: "Hotel Avenida" }).at(-1)!.closest("li") as HTMLElement;
    expect(within(hotel).getByText(/Acconto versato · 200,00\s€/)).toBeInTheDocument();
    expect(within(hotel).getByRole("link", { name: "Registra il saldo" })).toBeInTheDocument();
  });
});
