import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router";
import { describeApiError } from "@/api/errors";
import { Card, FormAlert } from "@/components/ui";
import { itemKeys } from "@/features/board-itinerary/api";
import { budgetKeys } from "@/features/budget/api";
import { deleteTrip, type TripDetail, tripKeys, updateTrip } from "./api";
import { ConfirmAction } from "./ConfirmAction";
import type { TripFormValues } from "./schemas";
import { TripForm } from "./TripForm";

export function TripSettingsCard({ trip }: { trip: TripDetail }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [saved, setSaved] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const onSubmit = async (values: TripFormValues) => {
    setSaved(false);
    const updated = await updateTrip(trip.id, {
      title: values.title,
      destination: values.destination,
      start_date: values.start_date,
      end_date: values.end_date,
      budget_visibility: values.budgets_public ? "PUBLIC" : "PRIVATE",
    });
    queryClient.setQueryData(tripKeys.detail(trip.id), updated);
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: tripKeys.all }),
      queryClient.invalidateQueries({ queryKey: tripKeys.members(trip.id) }),
      // Cambiando le date alcune tappe possono passare a "Da riprogrammare"
      queryClient.invalidateQueries({ queryKey: itemKeys.list(trip.id) }),
      // La visibilità dei budget decide se mostrare la soglia comune
      queryClient.invalidateQueries({ queryKey: budgetKeys.all(trip.id) }),
    ]);
    setSaved(true);
  };

  const onDelete = async () => {
    setDeleteError(null);
    try {
      await deleteTrip(trip.id);
      queryClient.removeQueries({ queryKey: tripKeys.detail(trip.id) });
      queryClient.removeQueries({ queryKey: tripKeys.members(trip.id) });
      queryClient.removeQueries({ queryKey: itemKeys.list(trip.id) });
      queryClient.removeQueries({ queryKey: budgetKeys.all(trip.id) });
      await queryClient.invalidateQueries({ queryKey: tripKeys.all });
      await navigate("/trips", { replace: true });
    } catch (error) {
      setDeleteError(describeApiError(error));
    }
  };

  return (
    <Card title="Impostazioni del viaggio">
      <TripForm
        // Dopo un salvataggio il form riparte dai valori aggiornati
        key={`${trip.title}|${trip.destination}|${trip.start_date}|${trip.end_date}|${trip.budget_visibility}`}
        mode="edit"
        defaultValues={{
          title: trip.title,
          destination: trip.destination ?? "",
          start_date: trip.start_date ?? "",
          end_date: trip.end_date ?? "",
          base_currency: trip.base_currency,
          budgets_public: trip.budget_visibility === "PUBLIC",
          personal_budget_limit: "",
        }}
        submitLabel="Salva modifiche"
        pendingLabel="Salvataggio…"
        onSubmit={onSubmit}
      />
      <FormAlert message={saved ? "Viaggio aggiornato." : null} tone="success" />
      <div className="space-y-2 border-t border-slate-100 pt-4">
        <FormAlert message={deleteError} />
        <ConfirmAction
          label="Elimina viaggio"
          confirmLabel="Elimina definitivamente"
          description={`"${trip.title}" verrà eliminato per tutti i partecipanti, insieme al suo storico. Non si può annullare.`}
          onConfirm={onDelete}
        />
      </div>
    </Card>
  );
}
