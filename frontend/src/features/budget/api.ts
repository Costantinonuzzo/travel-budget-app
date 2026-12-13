import { keepPreviousData, queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/api/client";
import type { ItemCategory } from "@/features/board-itinerary/api";
import type { BudgetScope } from "@/stores/tripUiStore";

export type SemaphoreStatus = "GREEN" | "YELLOW" | "RED" | "NO_DATA";

export interface CategoryAmounts {
  spent: string;
  planned: string;
}

export interface PersonalBudget {
  budget_limit: string | null;
  spent: string;
  planned: string;
  remaining: string | null;
  utilization_pct: number | null;
  by_category: Record<ItemCategory, CategoryAmounts>;
}

export interface GroupSemaphore {
  status: SemaphoreStatus;
  message: string;
  members_in_scope: number;
  members_with_budget: number;
  common_threshold_visible: boolean;
  common_threshold: string | null;
}

export interface BudgetSummary {
  base_currency: string;
  scope: BudgetScope;
  active_participants_count: number;
  confirmed_count: number;
  maybe_count: number;
  personal: PersonalBudget;
  group_semaphore: GroupSemaphore;
}

export interface BudgetSimulation {
  item_id: string;
  my_share: string | null;
  current: BudgetSummary;
  simulated: BudgetSummary;
}

export const budgetKeys = {
  all: (tripId: string) => ["budget", tripId] as const,
  summary: (tripId: string, scope: BudgetScope) => ["budget", tripId, scope] as const,
};

const budgetPath = (tripId: string, suffix: string, scope: BudgetScope) =>
  `/trips/${encodeURIComponent(tripId)}/budget${suffix}?scope=${scope}`;

export const budgetQuery = (tripId: string, scope: BudgetScope) =>
  queryOptions({
    queryKey: budgetKeys.summary(tripId, scope),
    queryFn: () => apiFetch<BudgetSummary>(budgetPath(tripId, "/summary", scope)),
    // Cambiando perimetro resta visibile il calcolo precedente finché arriva il nuovo
    placeholderData: keepPreviousData,
  });

export const simulateItem = (tripId: string, itemId: string, scope: BudgetScope) =>
  apiFetch<BudgetSimulation>(budgetPath(tripId, "/simulate", scope), { method: "POST", json: { item_id: itemId } });
