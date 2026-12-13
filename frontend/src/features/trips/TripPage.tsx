import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { describeApiError, isApiError } from "@/api/errors";
import { Badge, Card, FormAlert, InlineSpinner } from "@/components/ui";
import { formatDateRange } from "@/utils/date";
import { leaveTrip, type TripDetail, tripKeys, tripQuery } from "./api";
import { ConfirmAction } from "./ConfirmAction";
import { InviteCard } from "./InviteCard";
import { ROLE_LABELS } from "./labels";
import { MembersCard } from "./MembersCard";
import { MyParticipationCard } from "./MyParticipationCard";
import { TripSettingsCard } from "./TripSettingsCard";

function BackLink() {
  return (
    <Link to="/trips" className="text-sm text-slate-500 hover:text-slate-900">
      ← I tuoi viaggi
    </Link>
  );
}

function LeaveTripCard({ trip }: { trip: TripDetail }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);

  const onLeave = async () => {
    setError(null);
    try {
      await leaveTrip(trip.id);
      queryClient.removeQueries({ queryKey: tripKeys.detail(trip.id) });
      await queryClient.invalidateQueries({ queryKey: tripKeys.all });
      await navigate("/trips", { replace: true });
    } catch (err) {
      setError(describeApiError(err));
    }
  };

  return (
    <Card title="Esci dal viaggio">
      <FormAlert message={error} />
      <ConfirmAction
        label="Esci dal viaggio"
        confirmLabel="Sì, esci"
        description="Non vedrai più il viaggio. Per rientrare ti servirà di nuovo il link di invito."
        onConfirm={onLeave}
      />
    </Card>
  );
}

export function TripPage() {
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

  const isAdmin = trip.my_role === "ADMIN";
  const isParticipant = trip.my_role !== "VIEWER";

  return (
    <>
      <div>
        <BackLink />
        <div className="mt-1 flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-semibold tracking-tight">{trip.title}</h1>
          <Badge tone={isAdmin ? "emerald" : "slate"}>{ROLE_LABELS[trip.my_role]}</Badge>
        </div>
        <p className="mt-1 text-sm text-slate-500">
          {[trip.destination ?? "Destinazione da decidere", formatDateRange(trip.start_date, trip.end_date), trip.base_currency].join(
            " · ",
          )}
        </p>
      </div>

      {isAdmin && trip.invite ? <InviteCard trip={trip} invite={trip.invite} /> : null}
      {isParticipant ? <MyParticipationCard trip={trip} /> : null}
      {isParticipant ? (
        <MembersCard trip={trip} />
      ) : (
        <Card title="Accesso in sola lettura">
          <p className="text-sm text-slate-600">
            Puoi vedere i dettagli del viaggio e, quando ci sarà, l'itinerario confermato. Spese e budget restano
            riservati ai partecipanti.
          </p>
        </Card>
      )}

      <Card title="Prossimamente">
        <p className="text-sm text-slate-600">
          Proposte e voti, itinerario, spese e saldi arriveranno nei prossimi rilasci.
        </p>
      </Card>

      {isAdmin ? <TripSettingsCard trip={trip} /> : null}
      <LeaveTripCard trip={trip} />
    </>
  );
}
