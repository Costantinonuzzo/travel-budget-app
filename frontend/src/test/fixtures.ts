import type { InvitePreview, Member, TripDetail, TripSummary } from "@/features/trips/api";
import { USER } from "./mockApi";

export const TRIP_ID = "t-1";
export const INVITE_CODE = "codice-segreto-123456";

export function tripSummary(overrides: Partial<TripSummary> = {}): TripSummary {
  return {
    id: TRIP_ID,
    title: "Lisbona 2026",
    destination: "Lisbona",
    start_date: "2026-08-10",
    end_date: "2026-08-17",
    base_currency: "EUR",
    budget_visibility: "PRIVATE",
    status: "PLANNING",
    member_count: 2,
    my_role: "ADMIN",
    my_participation_status: "CONFIRMED",
    ...overrides,
  };
}

export function tripDetail(overrides: Partial<TripDetail> = {}): TripDetail {
  const role = overrides.my_role ?? "ADMIN";
  return {
    ...tripSummary(),
    created_by: USER.id,
    created_at: "2026-12-13T10:00:00Z",
    my_personal_budget_limit: "900.00",
    invite:
      role === "ADMIN" ? { invite_code: INVITE_CODE, invite_expires_at: "2099-12-27T10:00:00Z" } : null,
    ...overrides,
  };
}

export function member(overrides: Partial<Member> = {}): Member {
  return {
    user_id: USER.id,
    display_name: USER.display_name,
    role: "ADMIN",
    participation_status: "CONFIRMED",
    joined_at: "2026-12-13T10:00:00Z",
    personal_budget_limit: "900.00",
    ...overrides,
  };
}

export const GIULIA = member({
  user_id: "u-2",
  display_name: "Giulia",
  role: "EDITOR",
  participation_status: "MAYBE",
  personal_budget_limit: null,
});

export function invitePreview(overrides: Partial<InvitePreview> = {}): InvitePreview {
  return {
    title: "Lisbona 2026",
    destination: "Lisbona",
    start_date: "2026-08-10",
    end_date: null,
    base_currency: "EUR",
    organizer_name: "Giulia",
    member_count: 3,
    member_trip_id: null,
    ...overrides,
  };
}

/** Corpo JSON di una richiesta intercettata da mockApi. */
export function bodyOf(init: RequestInit | undefined): unknown {
  return typeof init?.body === "string" ? JSON.parse(init.body) : undefined;
}
