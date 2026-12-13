import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { describeApiError, serverFieldErrors } from "@/api/errors";
import { CheckboxField, FormField, SelectField } from "@/components/FormField";
import { Button, FormAlert } from "@/components/ui";
import { ITEM_CATEGORIES, PRICING_MODES } from "./api";
import { CATEGORY_LABELS, ITEM_ERROR_MESSAGES, PRICING_LABELS } from "./labels";
import { type ItemFormInput, type ItemFormValues, itemFormSchema } from "./schemas";

const FORM_FIELDS = new Set<string>([
  "title",
  "category",
  "pricing_mode",
  "estimated_cost_original",
  "external_url",
  "location_name",
  "start_datetime",
  "end_datetime",
]);

const CATEGORY_OPTIONS = [
  { value: "", label: "Scegli una categoria" },
  ...ITEM_CATEGORIES.map((value) => ({ value, label: CATEGORY_LABELS[value] })),
];

interface ItemFormProps {
  defaultValues: ItemFormInput;
  currency: string;
  submitLabel: string;
  onSubmit: (values: ItemFormValues) => Promise<void>;
  onCancel?: () => void;
}

/** Campi di una scheda, condivisi tra nuova proposta e modifica. */
export function ItemForm({ defaultValues, currency, submitLabel, onSubmit, onCancel }: ItemFormProps) {
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    control,
    formState: { errors, isSubmitting },
  } = useForm<ItemFormInput, unknown, ItemFormValues>({
    resolver: zodResolver(itemFormSchema),
    defaultValues,
  });
  const pricingMode = useWatch({ control, name: "pricing_mode" });

  const submit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await onSubmit(values);
    } catch (error) {
      const fieldErrors = serverFieldErrors(error).filter((e) => FORM_FIELDS.has(e.field));
      for (const { field, message } of fieldErrors) {
        setError(field as keyof ItemFormInput, { message });
      }
      if (fieldErrors.length === 0) setFormError(describeApiError(error, ITEM_ERROR_MESSAGES));
    }
  });

  return (
    <form onSubmit={(e) => void submit(e)} noValidate className="space-y-4">
      <FormAlert message={formError} />
      <FormField
        label="Titolo"
        placeholder="Es. Cena da Ramiro, Volo Milano–Lisbona"
        error={errors.title?.message}
        {...register("title")}
      />
      <SelectField
        label="Categoria"
        options={CATEGORY_OPTIONS}
        error={errors.category?.message}
        {...register("category")}
      />

      <fieldset className="space-y-2">
        <legend className="text-sm font-medium text-slate-700">Come si divide il costo</legend>
        <div className="grid gap-2 sm:grid-cols-2">
          {PRICING_MODES.map((mode) => (
            <label
              key={mode}
              className="flex cursor-pointer gap-3 rounded-xl border border-slate-300 p-3 has-checked:border-slate-900 has-checked:bg-slate-50"
            >
              <input type="radio" value={mode} className="mt-1" {...register("pricing_mode")} />
              <span>
                <span className="block text-sm font-medium">{PRICING_LABELS[mode].title}</span>
                <span className="block text-xs text-slate-500">{PRICING_LABELS[mode].description}</span>
              </span>
            </label>
          ))}
        </div>
        {errors.pricing_mode ? <p className="text-sm text-red-600">{errors.pricing_mode.message}</p> : null}
      </fieldset>

      <FormField
        label={
          pricingMode === "FIXED_PER_PERSON" ? `Prezzo a persona (${currency})` : `Costo stimato totale (${currency})`
        }
        inputMode="decimal"
        placeholder="Es. 120 o 35,50"
        hint="Facoltativo: se non lo sai ancora lascia vuoto, conta come 0."
        error={errors.estimated_cost_original?.message}
        {...register("estimated_cost_original")}
      />
      <FormField
        label="Link"
        type="url"
        inputMode="url"
        placeholder="https://…"
        hint="Facoltativo: annuncio, prenotazione o pagina del locale."
        error={errors.external_url?.message}
        {...register("external_url")}
      />
      <FormField
        label="Luogo"
        placeholder="Facoltativo"
        error={errors.location_name?.message}
        {...register("location_name")}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <FormField
          label="Inizio"
          type="datetime-local"
          hint="Ora della destinazione. Facoltativo."
          error={errors.start_datetime?.message}
          {...register("start_datetime")}
        />
        <FormField
          label="Fine"
          type="datetime-local"
          error={errors.end_datetime?.message}
          {...register("end_datetime")}
        />
      </div>
      <CheckboxField
        label="Dura più giorni"
        hint="Per alloggi o noleggi: compare in ogni giorno che copre."
        {...register("is_multi_day")}
      />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" pending={isSubmitting}>
          {isSubmitting ? "Salvataggio…" : submitLabel}
        </Button>
        {onCancel ? (
          <Button variant="ghost" disabled={isSubmitting} onClick={onCancel}>
            Annulla
          </Button>
        ) : null}
      </div>
    </form>
  );
}
