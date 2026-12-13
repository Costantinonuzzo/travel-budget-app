import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/api/client";

export type MemberRole = "ADMIN" | "EDITOR" | "VIEWER";
export type ParticipationStatus = "CONFIRMED" | "MAYBE" | "WITHDRAWN_OPEN_BALANCE" | "LEFT";
export type SelectableStatus = Extract<ParticipationStatus, "CONFIRMED" | "MAYBE">;
export type BudgetVisibility = "PRIVATE" | "PUBLIC";

export interface TripSummary {
  id: string;
  title: string;
  destination: string | null;
  start_date: string | null;
  end_date: string | null;
  base_currency: string;
  budget_visibility: BudgetVisibility;
  status: string;
  member_count: number;
  my_role: MemberRole;
  my_participation_status: ParticipationStatus;
}

export interface InviteInfo {
  invite_code: string;
  invite_expires_at: string;
}

export interface TripDetail extends TripSummary {
  created_by: string;
  created_at: string;
  my_personal_budget_limit: string | null;
  /** Solo per gli ADMIN. */
  invite: InviteInfo | null;
}

export interface InvitePreview {
  title: string;
  destination: string | null;
  start_date: string | null;
  end_date: string | null;
  base_currency: string;
  organizer_name: string;
  member_count: number;
  /** Valorizzato se l'utente autenticato è già membro. */
  member_trip_id: string | null;
}

export interface Member {
  user_id: string;
  display_name: string;
  role: MemberRole;
  participation_status: ParticipationStatus;
  joined_at: string;
  personal_budget_limit: string | null;
}

export interface LeaveResult {
  participation_status: ParticipationStatus;
  open_balance: string;
}

export interface TripCreateInput {
  title: string;
  destination?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  base_currency?: string;
  budget_visibility?: BudgetVisibility;
  personal_budget_limit?: string | null;
}

export type TripUpdateInput = Partial<
  Pick<TripCreateInput, "title" | "destination" | "start_date" | "end_date" | "budget_visibility">
>;

export interface JoinInput {
  participation_status: SelectableStatus;
  personal_budget_limit: string | null;
}

export interface MemberSelfUpdateInput {
  participation_status?: SelectableStatus;
  personal_budget_limit?: string | null;
}

// Chiavi di cache allineate a docs/02-architecture/architettura_frontend...md §5
export const tripKeys = {
  all: ["trips"] as const,
  detail: (tripId: string) => ["trip", tripId] as const,
  members: (tripId: string) => ["members", tripId] as const,
  invite: (code: string, userId: string | null) => ["invite", code, userId ?? "anonimo"] as const,
};

export const tripsQuery = () =>
  queryOptions({ queryKey: tripKeys.all, queryFn: () => apiFetch<TripSummary[]>("/trips") });

export const tripQuery = (tripId: string) =>
  queryOptions({
    queryKey: tripKeys.detail(tripId),
    queryFn: () => apiFetch<TripDetail>(`/trips/${encodeURIComponent(tripId)}`),
  });

export const membersQuery = (tripId: string) =>
  queryOptions({
    queryKey: tripKeys.members(tripId),
    queryFn: () => apiFetch<Member[]>(`/trips/${encodeURIComponent(tripId)}/members`),
  });

export const invitePreviewQuery = (code: string, userId: string | null) =>
  queryOptions({
    queryKey: tripKeys.invite(code, userId),
    queryFn: () => apiFetch<InvitePreview>(`/invites/${encodeURIComponent(code)}`),
    retry: false,
  });

const tripPath = (tripId: string, suffix = "") => `/trips/${encodeURIComponent(tripId)}${suffix}`;

export const createTrip = (input: TripCreateInput) =>
  apiFetch<TripDetail>("/trips", { method: "POST", json: input });

export const updateTrip = (tripId: string, input: TripUpdateInput) =>
  apiFetch<TripDetail>(tripPath(tripId), { method: "PATCH", json: input });

export const deleteTrip = (tripId: string) => apiFetch<void>(tripPath(tripId), { method: "DELETE" });

export const regenerateInvite = (tripId: string, expiresInDays?: number) =>
  apiFetch<InviteInfo>(tripPath(tripId, "/invite/regenerate"), {
    method: "POST",
    json: expiresInDays === undefined ? undefined : { expires_in_days: expiresInDays },
  });

export const joinTrip = (code: string, input: JoinInput) =>
  apiFetch<TripDetail>(`/invites/${encodeURIComponent(code)}/join`, { method: "POST", json: input });

export const updateMyMembership = (tripId: string, input: MemberSelfUpdateInput) =>
  apiFetch<Member>(tripPath(tripId, "/members/me"), { method: "PATCH", json: input });

export const changeMemberRole = (tripId: string, userId: string, role: MemberRole) =>
  apiFetch<Member>(tripPath(tripId, `/members/${encodeURIComponent(userId)}`), {
    method: "PATCH",
    json: { role },
  });

export const leaveTrip = (tripId: string) =>
  apiFetch<LeaveResult>(tripPath(tripId, "/members/me/leave"), { method: "POST" });

/** Link da condividere: l'anteprima pubblica dell'app, non l'API. */
export function inviteUrl(code: string): string {
  return `${window.location.origin}/invites/${encodeURIComponent(code)}`;
}
