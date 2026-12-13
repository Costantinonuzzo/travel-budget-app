import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link, Navigate, useSearchParams } from "react-router";
import { describeApiError } from "@/api/errors";
import { SelectField } from "@/components/FormField";
import { Badge, Button, Card, FormAlert, InlineSpinner } from "@/components/ui";
import { ITEM_CATEGORIES, itemKeys, itemsQuery, type TripItem } from "@/features/board-itinerary/api";
import { CATEGORY_LABELS } from "@/features/board-itinerary/labels";
import { budgetKeys } from "@/features/budget/api";
import { membersQuery, type TripDetail } from "@/features/trips/api";
import { ConfirmAction } from "@/features/trips/ConfirmAction";
import { useTrip } from "@/features/trips/tripContext";
import { useAuthStore } from "@/stores/authStore";
import { formatMoney, sumMoney } from "@/utils/money";
import {
  createExpense,
  deleteExpense,
  type Expense,
  type ExpenseInput,
  expenseKeys,
  expensesQuery,
  updateExpense,
} from "./api";
import { draftFromExpense, draftFromItem, emptyDraft, type Person, peopleFromMembers, withPeopleOf } from "./draft";
import { ExpenseForm } from "./ExpenseForm";
import { formatExpenseDate, payersText } from "./format";
import { EXPENSE_ERROR_MESSAGES, SPLIT_MODE_LABELS } from "./labels";

/** Dopo ogni scrittura: elenco spese, budget (speso e pianificato) e stato di pagamento delle tappe. */
function useRefreshAfterWrite(tripId: string) {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: expenseKeys.list(tripId) }),
      queryClient.invalidateQueries({ queryKey: budgetKeys.all(tripId) }),
      queryClient.invalidateQueries({ queryKey: itemKeys.list(tripId) }),
    ]);
}

function LinkedBadge({ expense }: { expense: Expense }) {
  if (!expense.linked_item_id) return null;
  const title = expense.linked_item_title ?? "tappa";
  return <Badge tone="emerald">{expense.is_deposit ? `Acconto · ${title}` : `Pagamento · ${title}`}</Badge>;
}

interface ExpenseRowProps {
  expense: Expense;
  trip: TripDetail;
  me: string;
  people: readonly Person[];
  items: readonly TripItem[];
  canWrite: boolean;
}

function ExpenseRow({ expense, trip, me, people, items, canWrite }: ExpenseRowProps) {
  const refresh = useRefreshAfterWrite(trip.id);
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const canEdit =
    canWrite && (trip.my_role === "ADMIN" || expense.created_by === me || expense.payers.some((p) => p.user_id === me));
  const currency = trip.base_currency;

  const onSave = async (input: ExpenseInput) => {
    await updateExpense(trip.id, expense.id, input);
    await refresh();
    setEditing(false);
  };

  const onDelete = async () => {
    setError(null);
    try {
      await deleteExpense(trip.id, expense.id);
      await refresh();
    } catch (err) {
      setError(describeApiError(err, EXPENSE_ERROR_MESSAGES));
    }
  };

  if (editing) {
    return (
      <li className="rounded-xl border border-slate-300 p-4">
        <ExpenseForm
          initial={draftFromExpense(expense)}
          people={withPeopleOf(people, expense)}
          items={items}
          me={me}
          currency={currency}
          submitLabel="Salva modifiche"
          onSubmit={onSave}
          onCancel={() => setEditing(false)}
        />
      </li>
    );
  }

  return (
    <li className="space-y-2 rounded-xl border border-slate-200 p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <h3 className="font-medium break-words">{expense.description}</h3>
          <p className="text-sm text-slate-500">
            {formatExpenseDate(expense.expense_date)} · {payersText(expense, me)}
          </p>
          <div className="flex flex-wrap gap-2">
            <Badge>{CATEGORY_LABELS[expense.category]}</Badge>
            <LinkedBadge expense={expense} />
          </div>
        </div>
        <div className="shrink-0 text-right">
          <p className="font-medium tabular-nums">{formatMoney(expense.amount_base, currency)}</p>
          <p className="text-sm text-slate-500">
            La tua quota{" "}
            <span className="font-medium text-slate-900 tabular-nums">{formatMoney(expense.my_share, currency)}</span>
          </p>
        </div>
      </div>
      <details className="text-sm">
        <summary className="cursor-pointer text-slate-600">
          Quote · {SPLIT_MODE_LABELS[expense.split_mode].toLowerCase()}
        </summary>
        <ul className="mt-2 space-y-1">
          {expense.splits.map((split) => (
            <li key={split.user_id} className="flex justify-between gap-3">
              <span>
                {split.display_name}
                {split.share_value ? ` (${split.share_value.replace(".", ",")}%)` : ""}
              </span>
              <span className="tabular-nums">{formatMoney(split.amount_owed_base, currency)}</span>
            </li>
          ))}
        </ul>
      </details>
      <FormAlert message={error} />
      {canEdit ? (
        <div className="flex flex-wrap items-start gap-2 border-t border-slate-100 pt-3">
          <Button variant="secondary" onClick={() => setEditing(true)}>
            Modifica
          </Button>
          <ConfirmAction
            label="Elimina"
            confirmLabel="Sì, elimina"
            description={`"${expense.description}" verrà tolta dalle spese. Resterà traccia nello storico.`}
            onConfirm={onDelete}
          />
        </div>
      ) : null}
    </li>
  );
}

/** Spese reali del viaggio: form rapido, filtri e propria quota su ogni spesa. */
export function ExpensesPage() {
  const trip = useTrip();
  const me = useAuthStore((s) => s.user?.id ?? "");
  const [params, setParams] = useSearchParams();
  const fromItem = params.get("item");
  const isParticipant = trip.my_role !== "VIEWER";
  const expenses = useQuery({ ...expensesQuery(trip.id), enabled: isParticipant });
  const members = useQuery({ ...membersQuery(trip.id), enabled: isParticipant });
  const items = useQuery({ ...itemsQuery(trip.id), enabled: isParticipant });
  const refresh = useRefreshAfterWrite(trip.id);
  const [adding, setAdding] = useState(false);
  const [idempotencyKey, setIdempotencyKey] = useState(() => crypto.randomUUID());
  const [notice, setNotice] = useState<string | null>(null);
  const [category, setCategory] = useState("");
  const [payer, setPayer] = useState("");
  const people = useMemo(() => peopleFromMembers(members.data ?? []), [members.data]);

  if (!isParticipant) return <Navigate to={`/trips/${trip.id}/itinerary`} replace />;

  const canWrite = trip.my_participation_status === "CONFIRMED" || trip.my_participation_status === "MAYBE";
  const linkedItem = fromItem ? items.data?.find((item) => item.id === fromItem) : undefined;
  const formOpen = canWrite && (adding || linkedItem !== undefined);

  const closeForm = () => {
    setAdding(false);
    // Ogni apertura del form è una nuova spesa: nuova chiave di idempotenza
    setIdempotencyKey(crypto.randomUUID());
    if (fromItem) setParams({}, { replace: true });
  };

  const onCreate = async (input: ExpenseInput) => {
    const created = await createExpense(trip.id, input, idempotencyKey);
    await refresh();
    closeForm();
    setNotice(
      `Spesa "${created.description}" registrata: la tua quota è ${formatMoney(created.my_share, trip.base_currency)}.`,
    );
  };

  const all = expenses.data ?? [];
  const visible = all.filter(
    (e) => (category === "" || e.category === category) && (payer === "" || e.payers.some((p) => p.user_id === payer)),
  );
  const loading = expenses.isPending || members.isPending || items.isPending;
  const loadError = expenses.error ?? members.error ?? items.error;

  return (
    <>
      {canWrite ? (
        <Card
          title="Nuova spesa"
          actions={
            formOpen ? null : (
              <Button onClick={() => setAdding(true)} className="py-1.5" disabled={loading}>
                Aggiungi spesa
              </Button>
            )
          }
        >
          {formOpen ? (
            <ExpenseForm
              key={idempotencyKey}
              initial={linkedItem ? draftFromItem(me, linkedItem) : emptyDraft(me)}
              people={people}
              items={items.data ?? []}
              me={me}
              currency={trip.base_currency}
              submitLabel="Salva spesa"
              onSubmit={onCreate}
              onCancel={closeForm}
            />
          ) : (
            <p className="text-sm text-slate-600">
              Registra cosa avete speso e chi ha pagato: l'app divide le quote al centesimo e aggiorna il budget di
              ciascuno.
            </p>
          )}
        </Card>
      ) : (
        <Card title="Spese in sola consultazione">
          <p className="text-sm text-slate-600">
            Ti sei ritirato dal viaggio: vedi le spese in cui compari, ma non puoi aggiungerne o modificarle.
          </p>
        </Card>
      )}

      <FormAlert message={notice} tone="success" />
      {loading ? <InlineSpinner label="Carico le spese…" /> : null}
      {loadError ? <FormAlert message={describeApiError(loadError)} /> : null}

      {expenses.data && all.length === 0 ? (
        <Card title="Ancora nessuna spesa">
          <p className="text-sm text-slate-600">
            Quando qualcuno paga qualcosa per il gruppo, registralo qui. Per una tappa già in programma puoi partire
            dall'
            <Link to={`/trips/${trip.id}/itinerary`} className="font-medium text-slate-900 underline">
              itinerario
            </Link>{" "}
            con «Registra pagamento».
          </p>
        </Card>
      ) : null}

      {all.length > 0 ? (
        <Card title={`Spese del gruppo (${all.length})`}>
          <p className="text-sm text-slate-600">
            Totale{" "}
            <span className="font-medium text-slate-900">
              {formatMoney(sumMoney(all.map((e) => e.amount_base)), trip.base_currency)}
            </span>{" "}
            · La tua quota{" "}
            <span className="font-medium text-slate-900">
              {formatMoney(sumMoney(all.map((e) => e.my_share)), trip.base_currency)}
            </span>
          </p>
          <div className="grid gap-3 sm:grid-cols-2">
            <SelectField
              label="Filtra per categoria"
              options={[
                { value: "", label: "Tutte" },
                ...ITEM_CATEGORIES.map((value) => ({ value, label: CATEGORY_LABELS[value] })),
              ]}
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            />
            <SelectField
              label="Filtra per chi ha pagato"
              options={[
                { value: "", label: "Chiunque" },
                ...people.map((p) => ({ value: p.user_id, label: p.display_name })),
              ]}
              value={payer}
              onChange={(e) => setPayer(e.target.value)}
            />
          </div>
          {visible.length === 0 ? (
            <p className="text-sm text-slate-500">Nessuna spesa con questi filtri.</p>
          ) : (
            <ul className="space-y-3">
              {visible.map((expense) => (
                <ExpenseRow
                  key={expense.id}
                  expense={expense}
                  trip={trip}
                  me={me}
                  people={people}
                  items={items.data ?? []}
                  canWrite={canWrite}
                />
              ))}
            </ul>
          )}
        </Card>
      ) : null}
    </>
  );
}
