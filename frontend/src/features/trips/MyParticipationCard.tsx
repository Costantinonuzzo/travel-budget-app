import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { describeApiError } from "@/api/errors";
import { FormField } from "@/components/FormField";
import { Button, Card, FormAlert } from "@/components/ui";
import { itemKeys } from "@/features/board-itinerary/api";
import { budgetKeys } from "@/features/budget/api";
import { type TripDetail, tripKeys, updateMyMembership } from "./api";
import { StatusChoice } from "./StatusChoice";
import { type ParticipationInput, type ParticipationValues, participationSchema } from "./schemas";

export function MyParticipationCard({ trip }: { trip: TripDetail }) {
  const queryClient = useQueryClient();
  const [message, setMessage] = useState<{ text: string; tone: "error" | "success" } | null>(null);
  const editable = trip.my_participation_status === "CONFIRMED" || trip.my_participation_status === "MAYBE";
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting, isDirty },
    reset,
  } = useForm<ParticipationInput, unknown, ParticipationValues>({
    resolver: zodResolver(participationSchema),
    values: {
      participation_status: trip.my_participation_status === "MAYBE" ? "MAYBE" : "CONFIRMED",
      // Nel campo l'importo si mostra all'italiana ("850,50"); il server riceve "850.50"
      personal_budget_limit: trip.my_personal_budget_limit?.replace(".", ",") ?? "",
    },
  });

  const submit = handleSubmit(async (values) => {
    setMessage(null);
    try {
      const member = await updateMyMembership(trip.id, values);
      queryClient.setQueryData<TripDetail>(tripKeys.detail(trip.id), (old) =>
        old
          ? {
              ...old,
              my_participation_status: member.participation_status,
              my_personal_budget_limit: member.personal_budget_limit,
            }
          : old,
      );
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: tripKeys.members(trip.id) }),
        queryClient.invalidateQueries({ queryKey: tripKeys.all }),
        // Le quote a testa contano solo i confermati
        queryClient.invalidateQueries({ queryKey: itemKeys.list(trip.id) }),
        queryClient.invalidateQueries({ queryKey: budgetKeys.all(trip.id) }),
      ]);
      reset(undefined, { keepValues: true });
      setMessage({ text: "Modifiche salvate.", tone: "success" });
    } catch (error) {
      setMessage({ text: describeApiError(error), tone: "error" });
    }
  });

  return (
    <Card title="La tua partecipazione">
      {editable ? (
        <form onSubmit={(e) => void submit(e)} noValidate className="space-y-4">
          <StatusChoice register={register("participation_status")} />
          <FormField
            label="Il tuo budget massimo"
            inputMode="decimal"
            placeholder="Es. 850"
            hint={
              trip.budget_visibility === "PUBLIC"
                ? "In questo viaggio i budget sono visibili a tutti i partecipanti."
                : "Privato: lo vedi solo tu. Il gruppo lo usa in forma anonima per il semaforo."
            }
            error={errors.personal_budget_limit?.message}
            {...register("personal_budget_limit")}
          />
          <FormAlert message={message?.text ?? null} tone={message?.tone} />
          <Button type="submit" pending={isSubmitting} disabled={isSubmitting || !isDirty}>
            {isSubmitting ? "Salvataggio…" : "Salva"}
          </Button>
        </form>
      ) : (
        <p className="text-sm text-slate-600">
          Ti sei ritirato dal viaggio: resti visibile finché il tuo saldo non torna a zero.
        </p>
      )}
    </Card>
  );
}
