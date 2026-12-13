import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";
import { bodyOf, INVITE_CODE, invitePreview, member, TRIP_ID, tripDetail } from "@/test/fixtures";
import { apiError, jsonResponse, mockApi, tokenResponse } from "@/test/mockApi";
import { renderApp, resetAuthStore } from "@/test/renderApp";

const noSession = () => apiError(401, "REFRESH_TOKEN_INVALID");
const session = () => jsonResponse(200, tokenResponse());
const INVITE_URL = `/api/v1/invites/${INVITE_CODE}`;
const TRIP_URL = `/api/v1/trips/${TRIP_ID}`;
const joinedTrip = tripDetail({ my_role: "EDITOR", my_participation_status: "MAYBE", my_personal_budget_limit: "600.00" });

describe("Ingresso tramite invito", () => {
  beforeEach(() => {
    resetAuthStore();
  });

  it("mostra l'anteprima pubblica a chi non ha un account", async () => {
    mockApi({
      "POST /api/v1/auth/refresh": noSession,
      [`GET ${INVITE_URL}`]: () => jsonResponse(200, invitePreview()),
    });
    renderApp(`/invites/${INVITE_CODE}`);

    expect(await screen.findByRole("heading", { name: "Lisbona 2026" })).toBeInTheDocument();
    expect(screen.getByText("Giulia ti ha invitato a organizzare il viaggio insieme.")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Crea un account e unisciti" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ho già un account" })).toBeInTheDocument();
  });

  it("dopo la registrazione torna all'invito ed entra nel viaggio", async () => {
    const user = userEvent.setup();
    let joinBody: unknown;
    mockApi({
      "POST /api/v1/auth/refresh": noSession,
      "POST /api/v1/auth/register": () => jsonResponse(201, tokenResponse()),
      [`GET ${INVITE_URL}`]: () => jsonResponse(200, invitePreview()),
      [`POST ${INVITE_URL}/join`]: (init) => {
        joinBody = bodyOf(init);
        return jsonResponse(201, joinedTrip);
      },
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, joinedTrip),
      [`GET ${TRIP_URL}/members`]: () => jsonResponse(200, [member({ role: "EDITOR" })]),
    });
    renderApp(`/invites/${INVITE_CODE}`);

    await user.click(await screen.findByRole("link", { name: "Crea un account e unisciti" }));
    await user.type(await screen.findByLabelText("Nome visualizzato"), "Marco");
    await user.type(screen.getByLabelText("Email"), "marco@example.com");
    await user.type(screen.getByLabelText("Password"), "tre gatti a Lisbona");
    await user.type(screen.getByLabelText("Conferma password"), "tre gatti a Lisbona");
    await user.click(screen.getByRole("button", { name: "Crea account" }));

    await user.click(await screen.findByRole("radio", { name: /In forse/ }));
    await user.type(screen.getByLabelText("Il tuo budget massimo in EUR (facoltativo)"), "600");
    await user.click(screen.getByRole("button", { name: "Entra nel viaggio" }));

    expect(await screen.findByText("La tua partecipazione")).toBeInTheDocument();
    expect(joinBody).toEqual({ participation_status: "MAYBE", personal_budget_limit: "600.00" });
  });

  it("chi è già membro va direttamente al viaggio", async () => {
    mockApi({
      "POST /api/v1/auth/refresh": session,
      [`GET ${INVITE_URL}`]: () => jsonResponse(200, invitePreview({ member_trip_id: TRIP_ID })),
      [`GET ${TRIP_URL}`]: () => jsonResponse(200, tripDetail()),
      [`GET ${TRIP_URL}/members`]: () => jsonResponse(200, [member()]),
    });
    renderApp(`/invites/${INVITE_CODE}`);

    expect(await screen.findByLabelText("Link di invito")).toBeInTheDocument();
  });

  it("un link scaduto spiega cosa fare", async () => {
    mockApi({
      "POST /api/v1/auth/refresh": noSession,
      [`GET ${INVITE_URL}`]: () => apiError(410, "INVITE_EXPIRED"),
    });
    renderApp(`/invites/${INVITE_CODE}`);

    expect(await screen.findByRole("heading", { name: "Link scaduto" })).toBeInTheDocument();
    expect(screen.getByText(/Chiedi all'organizzatore di generarne uno nuovo/)).toBeInTheDocument();
  });

  it("un link inesistente viene riconosciuto", async () => {
    mockApi({
      "POST /api/v1/auth/refresh": noSession,
      [`GET ${INVITE_URL}`]: () => apiError(404, "RESOURCE_NOT_FOUND"),
    });
    renderApp(`/invites/${INVITE_CODE}`);

    expect(await screen.findByRole("heading", { name: "Link non valido" })).toBeInTheDocument();
  });
});
