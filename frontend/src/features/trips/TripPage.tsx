import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router";
import { describeApiError } from "@/api/errors";
import { Card, FormAlert } from "@/components/ui";
import { itemKeys } from "@/features/board-itinerary/api";
import { budgetKeys } from "@/features/budget/api";
import { leaveTrip, type TripDetail, tripKeys } from "./api";
import { ConfirmAction } from "./ConfirmAction";
import { InviteCard } from "./InviteCard";
import { MembersCard } from "./MembersCard";
import { MyParticipationCard } from "./MyParticipationCard";
import { useTrip } from "./tripContext";
import { TripSettingsCard } from "./TripSettingsCard";

function LeaveTripCard({ trip }: { trip: TripDetail }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);

  const onLeave = async () => {
    setError(null);
    try {
      await leaveTrip(trip.id);
      queryClient.removeQueries({ queryKey: tripKeys.detail(trip.id) });
      queryClient.removeQueries({ queryKey: itemKeys.list(trip.id) });
      queryClient.removeQueries({ queryKey: budgetKeys.all(trip.id) });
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

/** Panoramica del viaggio: invito, partecipazione, membri e impostazioni. */
export function TripPage() {
  const trip = useTrip();
  const isAdmin = trip.my_role === "ADMIN";
  const isParticipant = trip.my_role !== "VIEWER";

  return (
    <>
      {isAdmin && trip.invite ? <InviteCard trip={trip} invite={trip.invite} /> : null}
      {isParticipant ? <MyParticipationCard trip={trip} /> : null}
      {isParticipant ? (
        <MembersCard trip={trip} />
      ) : (
        <Card title="Accesso in sola lettura">
          <p className="text-sm text-slate-600">
            Puoi vedere i dettagli del viaggio e l'itinerario confermato. Proposte, spese e budget restano riservati
            ai partecipanti.
          </p>
        </Card>
      )}

      <Card title="Prossimamente">
        <p className="text-sm text-slate-600">
          Spese reali, saldi e pareggio dei conti arriveranno nei prossimi rilasci.
        </p>
      </Card>

      {isAdmin ? <TripSettingsCard trip={trip} /> : null}
      <LeaveTripCard trip={trip} />
    </>
  );
}
