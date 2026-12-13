import { useQuery } from "@tanstack/react-query";
import { useId, useState } from "react";
import { Link } from "react-router";
import { ITEM_CATEGORIES } from "@/features/board-itinerary/api";
import { CATEGORY_LABELS } from "@/features/board-itinerary/labels";
import type { TripDetail } from "@/features/trips/api";
import { useTripUiStore } from "@/stores/tripUiStore";
import { formatMoney, toDecimal } from "@/utils/money";
import { budgetQuery, type PersonalBudget } from "./api";
import { SemaphorePill } from "./SemaphorePill";

/** Percentuale della barra, tra 0 e 100, calcolata senza passare da number per i soldi. */
function widthPct(part: string, total: string): number {
  const max = toDecimal(total);
  if (max.lte(0)) return 0;
  return Math.min(100, Math.max(0, toDecimal(part).div(max).times(100).toNumber()));
}

/** Barra tripartita: Speso pieno, Pianificato tratteggiato, Residuo vuoto. */
function BudgetBar({ personal, currency }: { personal: PersonalBudget; currency: string }) {
  if (personal.budget_limit === null || personal.remaining === null) return null;
  const over = toDecimal(personal.remaining).isNegative();
  const spentPct = widthPct(personal.spent, personal.budget_limit);
  const plannedPct = Math.min(100 - spentPct, widthPct(personal.planned, personal.budget_limit));
  const used = toDecimal(personal.spent).plus(personal.planned);
  return (
    <div className="space-y-2">
      <div
        role="img"
        aria-label={`Usato ${formatMoney(used, currency)} su ${formatMoney(personal.budget_limit, currency)}`}
        className={`flex h-3 overflow-hidden rounded-full ${over ? "bg-red-100 ring-1 ring-red-500" : "bg-slate-100"}`}
      >
        <div className={over ? "bg-red-600" : "bg-slate-900"} style={{ width: `${spentPct}%` }} />
        <div
          className={over ? "bg-red-400" : "bg-slate-500"}
          style={{
            width: `${over ? 100 - spentPct : plannedPct}%`,
            backgroundImage: "repeating-linear-gradient(135deg, rgba(255,255,255,.35) 0 4px, transparent 4px 8px)",
          }}
        />
      </div>
      <dl className="grid grid-cols-3 gap-2 text-sm">
        <div>
          <dt className="text-slate-500">Speso</dt>
          <dd className="font-medium tabular-nums">{formatMoney(personal.spent, currency)}</dd>
        </div>
        <div>
          <dt className="text-slate-500">Pianificato</dt>
          <dd className="font-medium tabular-nums">{formatMoney(personal.planned, currency)}</dd>
        </div>
        <div>
          <dt className="text-slate-500">{over ? "Oltre il budget" : "Ti restano"}</dt>
          <dd className={`font-medium tabular-nums ${over ? "text-red-700" : ""}`}>
            {formatMoney(toDecimal(personal.remaining).abs(), currency)}
          </dd>
        </div>
      </dl>
    </div>
  );
}

/** Intestazione budget del viaggio: semaforo di gruppo e barra personale (solo partecipanti). */
export function BudgetHeader({ trip }: { trip: TripDetail }) {
  const scope = useTripUiStore((s) => s.budgetScope);
  const setScope = useTripUiStore((s) => s.setBudgetScope);
  const { data: budget, error } = useQuery(budgetQuery(trip.id, scope));
  const [open, setOpen] = useState(false);
  const detailsId = useId();

  if (error) {
    return (
      <p className="rounded-2xl border border-slate-200 bg-white p-4 text-sm text-slate-500">
        Budget non disponibile al momento.
      </p>
    );
  }
  if (!budget) {
    return (
      <p className="rounded-2xl border border-slate-200 bg-white p-4 text-sm text-slate-500" aria-busy="true">
        Calcolo il budget…
      </p>
    );
  }

  const { personal, group_semaphore: semaphore } = budget;
  const currency = budget.base_currency;
  const partial = semaphore.members_with_budget > 0 && semaphore.members_with_budget < semaphore.members_in_scope;

  return (
    <section aria-label="Budget" className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <SemaphorePill semaphore={semaphore} />
          {partial ? (
            <p className="text-xs text-slate-500">
              Calcolato su {semaphore.members_with_budget} di {semaphore.members_in_scope} partecipanti: gli altri non
              hanno indicato un budget.
            </p>
          ) : null}
          {semaphore.common_threshold !== null ? (
            <p className="text-xs text-slate-500">
              Soglia comune: {formatMoney(semaphore.common_threshold, currency)} (budget più basso tra i confermati)
            </p>
          ) : null}
        </div>
        {budget.maybe_count > 0 ? (
          <div
            role="group"
            aria-label="Calcola le quote su"
            className="flex rounded-full border border-slate-300 p-0.5 text-xs"
          >
            {(
              [
                ["CONFIRMED", `Solo confermati (${budget.confirmed_count})`],
                ["ALL", `Anche in forse (${budget.confirmed_count + budget.maybe_count})`],
              ] as const
            ).map(([value, label]) => (
              <button
                key={value}
                type="button"
                aria-pressed={scope === value}
                onClick={() => setScope(value)}
                className={`cursor-pointer rounded-full px-3 py-1 transition ${
                  scope === value ? "bg-slate-900 text-white" : "text-slate-700 hover:bg-slate-100"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        ) : null}
      </div>

      {personal.budget_limit === null ? (
        <p className="text-sm text-slate-600">
          Pianificato per te: <span className="font-medium">{formatMoney(personal.planned, currency)}</span>.{" "}
          <Link to={`/trips/${encodeURIComponent(trip.id)}`} className="font-medium text-slate-900 underline">
            Indica il tuo budget
          </Link>{" "}
          per vedere quanto ti resta.
        </p>
      ) : (
        <BudgetBar personal={personal} currency={currency} />
      )}

      <div>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={detailsId}
          onClick={() => setOpen((value) => !value)}
          className="cursor-pointer text-sm font-medium text-slate-600 hover:text-slate-900"
        >
          {open ? "Nascondi il dettaglio per categoria" : "Dettaglio per categoria"}
        </button>
        {open ? (
          <table id={detailsId} className="mt-3 w-full text-sm">
            <thead>
              <tr className="text-left text-slate-500">
                <th scope="col" className="font-normal">
                  Categoria
                </th>
                <th scope="col" className="text-right font-normal">
                  Speso
                </th>
                <th scope="col" className="text-right font-normal">
                  Pianificato
                </th>
              </tr>
            </thead>
            <tbody>
              {ITEM_CATEGORIES.map((category) => (
                <tr key={category} className="border-t border-slate-100">
                  <th scope="row" className="py-1.5 text-left font-normal">
                    {CATEGORY_LABELS[category]}
                  </th>
                  <td className="text-right tabular-nums">
                    {formatMoney(personal.by_category[category].spent, currency)}
                  </td>
                  <td className="text-right tabular-nums">
                    {formatMoney(personal.by_category[category].planned, currency)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : null}
      </div>
    </section>
  );
}
