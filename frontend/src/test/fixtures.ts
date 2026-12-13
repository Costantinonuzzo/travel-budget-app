import type { TripItem } from "@/features/board-itinerary/api";
import type { BudgetSummary, GroupSemaphore, PersonalBudget } from "@/features/budget/api";
import type { Expense } from "@/features/expenses/api";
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

export function tripItem(overrides: Partial<TripItem> = {}): TripItem {
  return {
    id: "i-1",
    title: "Cena da Ramiro",
    category: "FOOD",
    status: "PROPOSAL",
    pricing_mode: "TOTAL_SHARED",
    external_url: null,
    image_url: null,
    location_name: null,
    latitude: null,
    longitude: null,
    is_multi_day: false,
    start_datetime: null,
    end_datetime: null,
    created_by: USER.id,
    created_by_name: USER.display_name,
    created_at: "2026-12-13T10:00:00Z",
    updated_at: "2026-12-13T10:00:00Z",
    estimated_cost_original: "90.00",
    original_currency: "EUR",
    estimated_cost_base: "90.00",
    share_per_person: "30.00",
    participants_count: 3,
    my_participation: true,
    votes: { approve: 0, neutral: 0, oppose: 0 },
    my_vote: null,
    paid_amount_base: "0.00",
    payment_status: "UNPAID",
    ...overrides,
  };
}

/** Come vede la scheda un VIEWER: niente soldi, niente voti. */
export function viewerItem(overrides: Partial<TripItem> = {}): TripItem {
  return tripItem({
    estimated_cost_original: null,
    original_currency: null,
    estimated_cost_base: null,
    share_per_person: null,
    participants_count: null,
    my_participation: null,
    votes: null,
    my_vote: null,
    paid_amount_base: null,
    payment_status: null,
    ...overrides,
  });
}

const NO_AMOUNTS = { spent: "0.00", planned: "0.00" };

export function budgetSummary(
  overrides: { personal?: Partial<PersonalBudget>; group_semaphore?: Partial<GroupSemaphore> } & Partial<
    Omit<BudgetSummary, "personal" | "group_semaphore">
  > = {},
): BudgetSummary {
  const { personal, group_semaphore, ...rest } = overrides;
  return {
    base_currency: "EUR",
    scope: "CONFIRMED",
    active_participants_count: 2,
    confirmed_count: 2,
    maybe_count: 0,
    ...rest,
    personal: {
      budget_limit: "900.00",
      spent: "0.00",
      planned: "300.00",
      remaining: "600.00",
      utilization_pct: 33.33,
      by_category: {
        TRANSPORT: NO_AMOUNTS,
        ACCOMMODATION: { spent: "0.00", planned: "300.00" },
        ACTIVITY: NO_AMOUNTS,
        FOOD: NO_AMOUNTS,
        OTHER: NO_AMOUNTS,
      },
      ...personal,
    },
    group_semaphore: {
      status: "GREEN",
      message: "In budget per tutti",
      members_in_scope: 2,
      members_with_budget: 2,
      common_threshold_visible: false,
      common_threshold: null,
      ...group_semaphore,
    },
  };
}

export function expense(overrides: Partial<Expense> = {}): Expense {
  return {
    id: "e-1",
    description: "Cena al Time Out Market",
    category: "FOOD",
    expense_date: "2026-08-11T12:00:00Z",
    amount_original: "90.00",
    currency_original: "EUR",
    exchange_rate_frozen: "1.000000",
    amount_base: "90.00",
    is_bank_override: false,
    split_mode: "EQUAL",
    linked_item_id: null,
    linked_item_title: null,
    is_deposit: false,
    payers: [{ user_id: USER.id, display_name: USER.display_name, amount_paid_base: "90.00" }],
    splits: [
      { user_id: USER.id, display_name: USER.display_name, amount_owed_base: "45.00", share_value: null },
      { user_id: "u-3", display_name: "Luca", amount_owed_base: "45.00", share_value: null },
    ],
    my_share: "45.00",
    created_by: USER.id,
    created_by_name: USER.display_name,
    created_at: "2026-12-13T10:00:00Z",
    updated_at: "2026-12-13T10:00:00Z",
    ...overrides,
  };
}
