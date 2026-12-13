import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { describeApiError, serverFieldErrors } from "@/api/errors";
import { CheckboxField, FormField, SelectField } from "@/components/FormField";
import { FormAlert, SubmitButton } from "@/components/ui";
import { currencyOptions } from "@/utils/currencies";
import { type TripFormInput, type TripFormValues, tripFormSchema } from "./schemas";

const FORM_FIELDS = new Set<string>(["title", "destination", "start_date", "end_date", "base_currency"]);

interface TripFormProps {
  mode: "create" | "edit";
  defaultValues: TripFormInput;
  submitLabel: string;
  pendingLabel: string;
  onSubmit: (values: TripFormValues) => Promise<void>;
}

/** Campi del viaggio, condivisi tra creazione e modifica (in modifica la valuta è fissa). */
export function TripForm({ mode, defaultValues, submitLabel, pendingLabel, onSubmit }: TripFormProps) {
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<TripFormInput, unknown, TripFormValues>({
    resolver: zodResolver(tripFormSchema),
    defaultValues,
  });

  const submit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await onSubmit(values);
    } catch (error) {
      const fieldErrors = serverFieldErrors(error).filter((e) => FORM_FIELDS.has(e.field));
      for (const { field, message } of fieldErrors) {
        setError(field as keyof TripFormInput, { message });
      }
      if (fieldErrors.length === 0) setFormError(describeApiError(error));
    }
  });

  return (
    <form onSubmit={(e) => void submit(e)} noValidate className="space-y-4">
      <FormAlert message={formError} />
      <FormField
        label="Nome del viaggio"
        placeholder="Lisbona 2026"
        error={errors.title?.message}
        {...register("title")}
      />
      <FormField
        label="Destinazione"
        placeholder="Facoltativa, anche ancora da decidere"
        error={errors.destination?.message}
        {...register("destination")}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <FormField label="Dal" type="date" error={errors.start_date?.message} {...register("start_date")} />
        <FormField label="Al" type="date" error={errors.end_date?.message} {...register("end_date")} />
      </div>
      <SelectField
        label="Valuta del viaggio"
        disabled={mode === "edit"}
        hint={mode === "edit" ? "La valuta si sceglie alla creazione e non si può cambiare." : undefined}
        error={errors.base_currency?.message}
        options={currencyOptions(defaultValues.base_currency).map((code) => ({ value: code, label: code }))}
        {...register("base_currency")}
      />
      <CheckboxField
        label="Budget visibili tra i partecipanti"
        hint="Di norma ognuno vede solo il proprio budget. Attivalo solo se il gruppo è d'accordo."
        {...register("budgets_public")}
      />
      {mode === "create" ? (
        <FormField
          label="Il tuo budget massimo (facoltativo)"
          inputMode="decimal"
          placeholder="Es. 850"
          hint="Privato: lo vedi solo tu. Puoi inserirlo anche più tardi."
          error={errors.personal_budget_limit?.message}
          {...register("personal_budget_limit")}
        />
      ) : null}
      <SubmitButton pending={isSubmitting}>{isSubmitting ? pendingLabel : submitLabel}</SubmitButton>
    </form>
  );
}
