import { useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router";
import { useAuthStore } from "@/stores/authStore";
import { createTrip, tripKeys } from "./api";
import type { TripFormValues } from "./schemas";
import { TripForm } from "./TripForm";

export function CreateTripPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const currency = useAuthStore((s) => s.user?.preferred_currency) ?? "EUR";

  const onSubmit = async (values: TripFormValues) => {
    const trip = await createTrip({
      title: values.title,
      destination: values.destination,
      start_date: values.start_date,
      end_date: values.end_date,
      base_currency: values.base_currency,
      budget_visibility: values.budgets_public ? "PUBLIC" : "PRIVATE",
      personal_budget_limit: values.personal_budget_limit,
    });
    queryClient.setQueryData(tripKeys.detail(trip.id), trip);
    await queryClient.invalidateQueries({ queryKey: tripKeys.all });
    await navigate(`/trips/${trip.id}`, { replace: true });
  };

  return (
    <>
      <div>
        <Link to="/trips" className="text-sm text-slate-500 hover:text-slate-900">
          ← I tuoi viaggi
        </Link>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight">Nuovo viaggio</h1>
        <p className="mt-1 text-sm text-slate-500">
          Bastano il nome e la valuta: date e destinazione possono restare da decidere.
        </p>
      </div>
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <TripForm
          mode="create"
          defaultValues={{
            title: "",
            destination: "",
            start_date: "",
            end_date: "",
            base_currency: currency,
            budgets_public: false,
            personal_budget_limit: "",
          }}
          submitLabel="Crea viaggio"
          pendingLabel="Creazione in corso…"
          onSubmit={onSubmit}
        />
      </section>
    </>
  );
}
