import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { describeApiError } from "@/api/errors";
import { Badge, FormAlert, InlineSpinner } from "@/components/ui";
import { ServiceStatus } from "@/features/system/ServiceStatus";
import { useAuthStore } from "@/stores/authStore";
import { formatDateRange } from "@/utils/date";
import { type TripSummary, tripsQuery } from "./api";
import { ROLE_LABELS, STATUS_LABELS } from "./labels";

const NEW_TRIP_CLASS =
  "inline-flex rounded-xl bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-800";

function TripCard({ trip }: { trip: TripSummary }) {
  return (
    <li>
      <Link
        to={`/trips/${trip.id}`}
        className="block rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-slate-400"
      >
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="font-semibold">{trip.title}</h2>
            <p className="mt-1 text-sm text-slate-500">
              {[trip.destination, formatDateRange(trip.start_date, trip.end_date)].filter(Boolean).join(" · ")}
            </p>
          </div>
          <Badge>{ROLE_LABELS[trip.my_role]}</Badge>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          {trip.member_count === 1 ? "1 partecipante" : `${trip.member_count} partecipanti`} ·{" "}
          {STATUS_LABELS[trip.my_participation_status]} · {trip.base_currency}
        </p>
      </Link>
    </li>
  );
}

export function TripsPage() {
  const user = useAuthStore((s) => s.user);
  const { data: trips, isPending, error } = useQuery(tripsQuery());

  return (
    <>
      <div className="flex items-end justify-between gap-4">
        <div>
          <p className="text-sm text-slate-500">Ciao, {user?.display_name}!</p>
          <h1 className="text-2xl font-semibold tracking-tight">I tuoi viaggi</h1>
        </div>
        {trips && trips.length > 0 ? (
          <Link to="/trips/new" className={NEW_TRIP_CLASS}>
            Nuovo viaggio
          </Link>
        ) : null}
      </div>

      {isPending ? <InlineSpinner label="Carico i tuoi viaggi…" /> : null}
      {error ? <FormAlert message={describeApiError(error)} /> : null}

      {trips?.length === 0 ? (
        <section className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center">
          <h2 className="font-medium">Nessun viaggio, per ora</h2>
          <p className="mt-1 text-sm text-slate-500">
            Crea un viaggio e condividi il link di invito con il gruppo. Se hai ricevuto un link, aprilo per unirti.
          </p>
          <Link to="/trips/new" className={`${NEW_TRIP_CLASS} mt-4`}>
            Crea il primo viaggio
          </Link>
        </section>
      ) : null}

      {trips && trips.length > 0 ? (
        <ul className="space-y-3">
          {trips.map((trip) => (
            <TripCard key={trip.id} trip={trip} />
          ))}
        </ul>
      ) : null}

      <footer className="pt-4">
        <ServiceStatus />
      </footer>
    </>
  );
}
