import { type FormEvent, useMemo, useState } from "react";
import { describeApiError, serverFieldErrors } from "@/api/errors";
import { CheckboxField, FormField, SelectField } from "@/components/FormField";
import { Button, FormAlert } from "@/components/ui";
import { ITEM_CATEGORIES, type TripItem } from "@/features/board-itinerary/api";
import { CATEGORY_LABELS } from "@/features/board-itinerary/labels";
import { type ExpenseInput, SPLIT_MODES } from "./api";
import { type Check, type DraftField, type ExpenseDraft, type Person, validateDraft } from "./draft";
import { EXPENSE_ERROR_MESSAGES, SPLIT_MODE_LABELS } from "./labels";

const CATEGORY_OPTIONS = [
  { value: "", label: "Scegli una categoria" },
  ...ITEM_CATEGORIES.map((value) => ({ value, label: CATEGORY_LABELS[value] })),
];

// Campi del server -> campi del form
const SERVER_FIELDS: Record<string, DraftField> = {
  amount_original: "amount",
  description: "description",
  category: "category",
  expense_date: "date",
};

interface ExpenseFormProps {
  initial: ExpenseDraft;
  people: readonly Person[];
  /** Tappe a cui si può collegare la spesa (itinerario). */
  items: readonly TripItem[];
  me: string;
  currency: string;
  submitLabel: string;
  onSubmit: (input: ExpenseInput) => Promise<void>;
  onCancel: () => void;
}

function CheckLine({ check }: { check: Check }) {
  return (
    <p role="status" className={`text-sm ${check.ok ? "text-emerald-700" : "text-amber-700"}`}>
      {check.ok ? "✓ " : ""}
      {check.message}
    </p>
  );
}

function PersonAmount({
  person,
  value,
  suffix,
  label,
  onChange,
}: {
  person: Person;
  value: string;
  suffix: string;
  label: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="flex items-center justify-between gap-3 text-sm">
      <span className="min-w-0 truncate">{person.display_name}</span>
      <span className="flex items-center gap-2">
        <input
          inputMode="decimal"
          aria-label={`${label} di ${person.display_name}`}
          placeholder="0"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className="w-28 rounded-lg border border-slate-300 px-3 py-1.5 text-right text-sm outline-none focus:border-slate-900 focus:ring-2 focus:ring-slate-900/10"
        />
        <span className="w-8 text-slate-500">{suffix}</span>
      </span>
    </label>
  );
}

/** Form rapido di una spesa: importo, chi ha pagato e come dividere, con quadratura in tempo reale. */
export function ExpenseForm({
  initial,
  people,
  items,
  me,
  currency,
  submitLabel,
  onSubmit,
  onCancel,
}: ExpenseFormProps) {
  const [draft, setDraft] = useState(initial);
  const [submitted, setSubmitted] = useState(false);
  const [pending, setPending] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [serverErrors, setServerErrors] = useState<Partial<Record<DraftField, string>>>({});
  const result = useMemo(() => validateDraft(draft, people, currency), [draft, people, currency]);

  const set = <K extends keyof ExpenseDraft>(key: K, value: ExpenseDraft[K]) => {
    setDraft((old) => ({ ...old, [key]: value }));
    if (key in serverErrors) setServerErrors((old) => ({ ...old, [key]: undefined }));
  };
  const setFor = (key: "payerAmounts" | "percentages" | "exact", userId: string, value: string) =>
    setDraft((old) => ({ ...old, [key]: { ...old[key], [userId]: value } }));
  const toggleSelected = (userId: string, on: boolean) =>
    setDraft((old) => ({
      ...old,
      selected: on ? [...old.selected, userId] : old.selected.filter((id) => id !== userId),
    }));

  const errorFor = (field: DraftField) => serverErrors[field] ?? (submitted ? result.errors[field] : undefined);
  const balanced = result.payers.ok && result.split.ok;
  const linkable = items.filter((item) => item.status !== "PROPOSAL" || item.id === draft.linkedItemId);
  const confirmed = people.filter((p) => p.confirmed);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSubmitted(true);
    setFormError(null);
    if (!result.input) return;
    setPending(true);
    try {
      await onSubmit(result.input);
    } catch (error) {
      const mapped: Partial<Record<DraftField, string>> = {};
      for (const { field, message } of serverFieldErrors(error)) {
        const target = SERVER_FIELDS[field];
        if (target) mapped[target] = message;
      }
      setServerErrors(mapped);
      if (Object.keys(mapped).length === 0) setFormError(describeApiError(error, EXPENSE_ERROR_MESSAGES));
    } finally {
      setPending(false);
    }
  };

  return (
    <form onSubmit={(e) => void submit(e)} noValidate className="space-y-4">
      <FormAlert message={formError} />
      <div className="grid gap-4 sm:grid-cols-2">
        <FormField
          label={`Importo (${currency})`}
          inputMode="decimal"
          placeholder="Es. 45 o 12,50"
          autoFocus
          value={draft.amount}
          onChange={(e) => set("amount", e.target.value)}
          error={errorFor("amount")}
        />
        <FormField
          label="Data"
          type="date"
          value={draft.date}
          onChange={(e) => set("date", e.target.value)}
          error={errorFor("date")}
        />
      </div>
      <FormField
        label="Descrizione"
        placeholder="Es. Cena da Ramiro, taxi dall'aeroporto"
        maxLength={200}
        value={draft.description}
        onChange={(e) => set("description", e.target.value)}
        error={errorFor("description")}
      />
      <SelectField
        label="Categoria"
        options={CATEGORY_OPTIONS}
        value={draft.category}
        onChange={(e) => set("category", e.target.value as ExpenseDraft["category"])}
        error={errorFor("category")}
      />

      {linkable.length > 0 || draft.linkedItemId ? (
        <div className="space-y-2">
          <SelectField
            label="Collega a una tappa"
            hint="Facoltativo: così la tappa risulta pagata e non conta due volte nel budget."
            options={[
              { value: "", label: "Nessuna tappa" },
              ...linkable.map((item) => ({ value: item.id, label: item.title })),
            ]}
            value={draft.linkedItemId}
            onChange={(e) => set("linkedItemId", e.target.value)}
          />
          {draft.linkedItemId ? (
            <CheckboxField
              label="È un acconto"
              hint="Il resto stimato della tappa resta nel pianificato finché non registri il saldo."
              checked={draft.isDeposit}
              onChange={(e) => set("isDeposit", e.target.checked)}
            />
          ) : null}
        </div>
      ) : null}

      <fieldset className="space-y-2 rounded-xl border border-slate-200 p-4">
        <legend className="px-1 text-sm font-medium text-slate-700">Chi ha pagato</legend>
        {draft.payersMultiple ? (
          <div className="space-y-2">
            {people.map((person) => (
              <PersonAmount
                key={person.user_id}
                person={person}
                label="Pagato"
                suffix={currency}
                value={draft.payerAmounts[person.user_id] ?? ""}
                onChange={(value) => setFor("payerAmounts", person.user_id, value)}
              />
            ))}
          </div>
        ) : (
          <SelectField
            label="Ha pagato"
            options={people.map((p) => ({
              value: p.user_id,
              label: p.user_id === me ? `${p.display_name} (tu)` : p.display_name,
            }))}
            value={draft.payer}
            onChange={(e) => set("payer", e.target.value)}
          />
        )}
        <CheckboxField
          label="Hanno pagato più persone"
          checked={draft.payersMultiple}
          onChange={(e) => set("payersMultiple", e.target.checked)}
        />
        {draft.payersMultiple ? <CheckLine check={result.payers} /> : null}
      </fieldset>

      <fieldset className="space-y-3 rounded-xl border border-slate-200 p-4">
        <legend className="px-1 text-sm font-medium text-slate-700">Come dividere</legend>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {SPLIT_MODES.map((mode) => (
            <label
              key={mode}
              className="flex cursor-pointer items-center justify-center rounded-lg border border-slate-300 px-2 py-1.5 text-center text-sm has-checked:border-slate-900 has-checked:bg-slate-900 has-checked:text-white has-focus-visible:ring-2 has-focus-visible:ring-slate-900/30"
            >
              <input
                type="radio"
                name="split_mode"
                value={mode}
                checked={draft.mode === mode}
                onChange={() => set("mode", mode)}
                className="sr-only"
              />
              {SPLIT_MODE_LABELS[mode]}
            </label>
          ))}
        </div>

        {draft.mode === "EQUAL" ? (
          <p className="text-sm text-slate-600">
            {confirmed.length > 0
              ? `Tra tutti i confermati: ${confirmed.map((p) => p.display_name).join(", ")}.`
              : "Nel viaggio non ci sono ancora viaggiatori confermati."}
          </p>
        ) : null}
        {draft.mode === "SELECTIVE" ? (
          <div className="space-y-2">
            {people.map((person) => (
              <CheckboxField
                key={person.user_id}
                label={person.display_name}
                checked={draft.selected.includes(person.user_id)}
                onChange={(e) => toggleSelected(person.user_id, e.target.checked)}
              />
            ))}
          </div>
        ) : null}
        {draft.mode === "PERCENTAGE" ? (
          <div className="space-y-2">
            {people.map((person) => (
              <PersonAmount
                key={person.user_id}
                person={person}
                label="Percentuale"
                suffix="%"
                value={draft.percentages[person.user_id] ?? ""}
                onChange={(value) => setFor("percentages", person.user_id, value)}
              />
            ))}
          </div>
        ) : null}
        {draft.mode === "EXACT" ? (
          <div className="space-y-2">
            {people.map((person) => (
              <PersonAmount
                key={person.user_id}
                person={person}
                label="Quota"
                suffix={currency}
                value={draft.exact[person.user_id] ?? ""}
                onChange={(value) => setFor("exact", person.user_id, value)}
              />
            ))}
          </div>
        ) : null}
        <CheckLine check={result.split} />
      </fieldset>

      <div className="flex flex-wrap items-center gap-2">
        {/* Si salva solo quando paganti e quote quadrano con il totale */}
        <Button type="submit" pending={pending} disabled={pending || !balanced}>
          {pending ? "Salvataggio…" : submitLabel}
        </Button>
        <Button variant="ghost" disabled={pending} onClick={onCancel}>
          Annulla
        </Button>
      </div>
    </form>
  );
}
