import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, Navigate, useLocation, useNavigate, useParams } from "react-router";
import { describeApiError, isApiError } from "@/api/errors";
import { FormField } from "@/components/FormField";
import { FormAlert, FullPageSpinner, SubmitButton } from "@/components/ui";
import { AuthLayout } from "@/features/auth/AuthLayout";
import { useAuthStore } from "@/stores/authStore";
import { formatDateRange } from "@/utils/date";
import { type InvitePreview, invitePreviewQuery, joinTrip, tripKeys } from "./api";
import { type ParticipationInput, type ParticipationValues, participationSchema } from "./schemas";
import { StatusChoice } from "./StatusChoice";

const LINK_BUTTON =
  "block w-full rounded-xl px-4 py-2.5 text-center text-sm font-medium transition";

function PreviewSummary({ preview }: { preview: InvitePreview }) {
  return (
    <dl className="space-y-1 rounded-xl bg-slate-50 p-4 text-sm">
      <div className="flex justify-between gap-3">
        <dt className="text-slate-500">Destinazione</dt>
        <dd className="font-medium">{preview.destination ?? "Da decidere"}</dd>
      </div>
      <div className="flex justify-between gap-3">
        <dt className="text-slate-500">Date</dt>
        <dd className="font-medium">{formatDateRange(preview.start_date, preview.end_date)}</dd>
      </div>
      <div className="flex justify-between gap-3">
        <dt className="text-slate-500">Partecipanti</dt>
        <dd className="font-medium">{preview.member_count}</dd>
      </div>
    </dl>
  );
}

function JoinForm({ code, preview }: { code: string; preview: InvitePreview }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ParticipationInput, unknown, ParticipationValues>({
    resolver: zodResolver(participationSchema),
    defaultValues: { participation_status: "CONFIRMED", personal_budget_limit: "" },
  });

  const submit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      const trip = await joinTrip(code, values);
      queryClient.setQueryData(tripKeys.detail(trip.id), trip);
      await queryClient.invalidateQueries({ queryKey: tripKeys.all });
      await navigate(`/trips/${trip.id}`, { replace: true });
    } catch (error) {
      setFormError(describeApiError(error));
    }
  });

  return (
    <form onSubmit={(e) => void submit(e)} noValidate className="space-y-4">
      <FormAlert message={formError} />
      <StatusChoice register={register("participation_status")} />
      <FormField
        label={`Il tuo budget massimo in ${preview.base_currency} (facoltativo)`}
        inputMode="decimal"
        placeholder="Es. 850"
        hint="🔒 Privato: visibile solo a te, usato in forma anonima per il semaforo del gruppo."
        error={errors.personal_budget_limit?.message}
        {...register("personal_budget_limit")}
      />
      <SubmitButton pending={isSubmitting}>{isSubmitting ? "Ingresso in corso…" : "Entra nel viaggio"}</SubmitButton>
    </form>
  );
}

function InviteProblem({ title, message }: { title: string; message: string }) {
  return (
    <AuthLayout title={title} subtitle={message}>
      <Link to="/trips" className={`${LINK_BUTTON} border border-slate-300 hover:bg-slate-100`}>
        Vai ai tuoi viaggi
      </Link>
    </AuthLayout>
  );
}

/** Ingresso tramite link: anteprima pubblica, poi accesso/registrazione e scelta della partecipazione. */
export function InvitePage() {
  const { inviteCode = "" } = useParams();
  const location = useLocation();
  const status = useAuthStore((s) => s.status);
  const userId = useAuthStore((s) => s.user?.id ?? null);
  const { data: preview, error, isPending } = useQuery({
    ...invitePreviewQuery(inviteCode, userId),
    // Aspettiamo di sapere se c'è una sessione: l'anteprima cambia per chi è già membro
    enabled: status !== "unknown",
  });

  if (status === "unknown" || isPending) return <FullPageSpinner />;

  if (error) {
    if (isApiError(error, 410)) {
      return (
        <InviteProblem
          title="Link scaduto"
          message="Questo link di invito non è più valido. Chiedi all'organizzatore di generarne uno nuovo."
        />
      );
    }
    if (isApiError(error, 404)) {
      return (
        <InviteProblem
          title="Link non valido"
          message="Controlla di aver copiato tutto il link, oppure chiedine uno nuovo all'organizzatore."
        />
      );
    }
    return <InviteProblem title="Qualcosa è andato storto" message={describeApiError(error)} />;
  }

  if (preview.member_trip_id) return <Navigate to={`/trips/${preview.member_trip_id}`} replace />;

  const subtitle = `${preview.organizer_name} ti ha invitato a organizzare il viaggio insieme.`;
  const from = { from: location.pathname };

  return (
    <AuthLayout title={preview.title} subtitle={subtitle}>
      <PreviewSummary preview={preview} />
      {status === "authenticated" ? (
        <JoinForm code={inviteCode} preview={preview} />
      ) : (
        <div className="space-y-2">
          <Link to="/register" state={from} className={`${LINK_BUTTON} bg-slate-900 text-white hover:bg-slate-800`}>
            Crea un account e unisciti
          </Link>
          <Link to="/login" state={from} className={`${LINK_BUTTON} border border-slate-300 hover:bg-slate-100`}>
            Ho già un account
          </Link>
        </div>
      )}
    </AuthLayout>
  );
}
