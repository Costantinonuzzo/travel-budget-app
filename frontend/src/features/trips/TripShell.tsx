import { useQuery } from "@tanstack/react-query";
import { Link, NavLink, Outlet, useParams } from "react-router";
import { describeApiError, isApiError } from "@/api/errors";
import { Badge, FormAlert, InlineSpinner } from "@/components/ui";
import { BudgetHeader } from "@/features/budget/BudgetHeader";
import { formatDateRange } from "@/utils/date";
import { tripQuery } from "./api";
import { ROLE_LABELS } from "./labels";

function BackLink() {
  return (
    <Link to="/trips" className="text-sm text-slate-500 hover:text-slate-900">
      ← I tuoi viaggi
    </Link>
  );
}

const tabClass = ({ isActive }: { isActive: boolean }) =>
  `-mb-px border-b-2 px-1 pb-2 text-sm font-medium transition ${
    isActive ? "border-slate-900 text-slate-900" : "border-transparent text-slate-500 hover:text-slate-900"
  }`;

/** Intestazione e schede del singolo viaggio; le pagine figlie ricevono il viaggio con useTrip(). */
export function TripShell() {
  const { tripId = "" } = useParams();
  const { data: trip, isPending, error } = useQuery(tripQuery(tripId));

  if (isPending) return <InlineSpinner label="Carico il viaggio…" />;

  if (error) {
    return (
      <>
        <BackLink />
        <FormAlert
          message={
            isApiError(error, 404) || isApiError(error, 422)
              ? "Viaggio non trovato, oppure non fai parte del gruppo."
              : describeApiError(error)
          }
        />
      </>
    );
  }

  const base = `/trips/${encodeURIComponent(trip.id)}`;

  return (
    <>
      <div>
        <BackLink />
        <div className="mt-1 flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-semibold tracking-tight">{trip.title}</h1>
          <Badge tone={trip.my_role === "ADMIN" ? "emerald" : "slate"}>{ROLE_LABELS[trip.my_role]}</Badge>
        </div>
        <p className="mt-1 text-sm text-slate-500">
          {[
            trip.destination ?? "Destinazione da decidere",
            formatDateRange(trip.start_date, trip.end_date),
            trip.base_currency,
          ].join(" · ")}
        </p>
      </div>
      {trip.my_role !== "VIEWER" ? <BudgetHeader trip={trip} /> : null}
      <nav aria-label="Sezioni del viaggio" className="flex gap-6 border-b border-slate-200">
        <NavLink to={base} end className={tabClass}>
          Panoramica
        </NavLink>
        {trip.my_role !== "VIEWER" ? (
          <NavLink to={`${base}/board`} className={tabClass}>
            Proposte
          </NavLink>
        ) : null}
        <NavLink to={`${base}/itinerary`} className={tabClass}>
          Itinerario
        </NavLink>
        {trip.my_role !== "VIEWER" ? (
          <NavLink to={`${base}/expenses`} className={tabClass}>
            Spese
          </NavLink>
        ) : null}
      </nav>
      <Outlet context={trip} />
    </>
  );
}
