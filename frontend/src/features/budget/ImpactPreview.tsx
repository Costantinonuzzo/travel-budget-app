import { formatMoney, toDecimal } from "@/utils/money";
import type { BudgetSimulation } from "./api";
import { SemaphorePill } from "./SemaphorePill";

/** Riquadro "Se la confermiamo": quota personale, residuo dopo e semaforo previsto. */
export function ImpactPreview({ simulation, currency }: { simulation: BudgetSimulation; currency: string }) {
  const after = simulation.simulated.personal;
  const remaining = after.remaining === null ? null : toDecimal(after.remaining);
  return (
    <div role="status" className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm">
      <p className="font-medium">Se la confermiamo</p>
      <p className="text-slate-700">
        {simulation.my_share === null ? (
          "Non partecipi: per te non cambia nulla."
        ) : (
          <>
            Per te +{formatMoney(simulation.my_share, currency)}
            {remaining === null
              ? ` · pianificato ${formatMoney(after.planned, currency)}`
              : remaining.isNegative()
                ? ` · saresti oltre il budget di ${formatMoney(remaining.abs(), currency)}`
                : ` · ti resterebbero ${formatMoney(remaining, currency)}`}
          </>
        )}
      </p>
      <SemaphorePill semaphore={simulation.simulated.group_semaphore} />
    </div>
  );
}
