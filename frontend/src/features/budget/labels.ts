import type { SemaphoreStatus } from "./api";

export const SEMAPHORE_STYLES: Record<SemaphoreStatus, { dot: string; pill: string; label: string }> = {
  GREEN: { dot: "bg-emerald-500", pill: "border-emerald-200 bg-emerald-50 text-emerald-900", label: "Verde" },
  YELLOW: { dot: "bg-amber-500", pill: "border-amber-200 bg-amber-50 text-amber-900", label: "Giallo" },
  RED: { dot: "bg-red-600", pill: "border-red-200 bg-red-50 text-red-900", label: "Rosso" },
  NO_DATA: { dot: "bg-slate-400", pill: "border-slate-200 bg-slate-50 text-slate-700", label: "Senza dati" },
};
