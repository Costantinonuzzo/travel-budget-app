import { create } from "zustand";

export type BudgetScope = "CONFIRMED" | "ALL";

interface TripUiState {
  /** Su chi dividere le quote nel budget: solo i confermati o anche gli "in forse". */
  budgetScope: BudgetScope;
  setBudgetScope: (scope: BudgetScope) => void;
}

export const useTripUiStore = create<TripUiState>()((set) => ({
  budgetScope: "CONFIRMED",
  setBudgetScope: (budgetScope) => set({ budgetScope }),
}));
