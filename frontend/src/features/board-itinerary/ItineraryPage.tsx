import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { describeApiError } from "@/api/errors";
import { Badge, Button, Card, FormAlert, InlineSpinner } from "@/components/ui";
import type { TripDetail } from "@/features/trips/api";
import { ConfirmAction } from "@/features/trips/ConfirmAction";
import { useTrip } from "@/features/trips/tripContext";
import { formatLongDay, formatWallClockTime } from "@/utils/date";
import { formatMoney } from "@/utils/money";
import { confirmItem, deleteItem, itemsQuery, setItemParticipation, type TripItem, updateItem } from "./api";
import { formValuesFromItem, useItemsCache } from "./cache";
import { ItemCost, ItemHeading } from "./ItemDetails";
import { ItemForm } from "./ItemForm";
import { buildItinerary } from "./itinerary";
import { formatItemUntil } from "./items";
import { CATEGORY_LABELS, ITEM_ERROR_MESSAGES } from "./labels";
import type { ItemFormValues } from "./schemas";

function ParticipationToggle({ item, trip }: { item: TripItem; trip: TripDetail }) {
  const cache = useItemsCache(trip.id);
  // Valore mostrato subito al clic, in attesa della risposta del server
  const [pendingValue, setPendingValue] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);
  if (item.my_participation === null || trip.my_participation_status !== "CONFIRMED") return null;

  const toggle = async (participating: boolean) => {
    setPendingValue(participating);
    setError(null);
    try {
      cache.upsert(await setItemParticipation(trip.id, item.id, participating));
    } catch (err) {
      setError(describeApiError(err, ITEM_ERROR_MESSAGES));
    } finally {
      setPendingValue(null);
    }
  };

  return (
    <div className="space-y-2">
      <label className="inline-flex cursor-pointer items-center gap-2 text-sm text-slate-700">
        <input
          type="checkbox"
          className="size-4 rounded border-slate-300"
          checked={pendingValue ?? item.my_participation}
          aria-busy={pendingValue !== null || undefined}
          onChange={(e) => {
            if (pendingValue === null) void toggle(e.target.checked);
          }}
        />
        Partecipo
      </label>
      <FormAlert message={error} />
    </div>
  );
}

/** Stato del pagamento della tappa e scorciatoia per registrare acconto o saldo. */
function PaymentLine({ item, trip }: { item: TripItem; trip: TripDetail }) {
  if (item.payment_status === null) return null;
  const active = trip.my_participation_status === "CONFIRMED" || trip.my_participation_status === "MAYBE";
  const paid = item.paid_amount_base ? formatMoney(item.paid_amount_base, trip.base_currency) : "";
  const link = `/trips/${trip.id}/expenses?item=${encodeURIComponent(item.id)}`;
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      {item.payment_status === "PAID" ? <Badge tone="emerald">Pagata · {paid}</Badge> : null}
      {item.payment_status === "DEPOSIT" ? <Badge tone="amber">Acconto versato · {paid}</Badge> : null}
      {active && item.payment_status !== "PAID" ? (
        <Link to={link} className="font-medium text-slate-900 underline underline-offset-2">
          {item.payment_status === "DEPOSIT" ? "Registra il saldo" : "Registra pagamento"}
        </Link>
      ) : null}
    </div>
  );
}

function StopCard({ item, trip, compact = false }: { item: TripItem; trip: TripDetail; compact?: boolean }) {
  const cache = useItemsCache(trip.id);
  const [editing, setEditing] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const isAdmin = trip.my_role === "ADMIN";
  const needsReschedule = item.status === "NEEDS_RESCHEDULE";

  const onEdit = async (values: ItemFormValues) => {
    cache.upsert(await updateItem(trip.id, item.id, values));
    setEditing(false);
  };

  const onReconfirm = async () => {
    setConfirming(true);
    setError(null);
    try {
      cache.upsert(await confirmItem(trip.id, item.id));
    } catch (err) {
      setError(describeApiError(err, ITEM_ERROR_MESSAGES));
    } finally {
      setConfirming(false);
    }
  };

  const onDelete = async () => {
    setError(null);
    try {
      await deleteItem(trip.id, item.id);
      cache.remove(item.id);
    } catch (err) {
      setError(describeApiError(err, ITEM_ERROR_MESSAGES));
    }
  };

  if (editing) {
    return (
      <li className="rounded-xl border border-slate-300 p-4">
        <ItemForm
          defaultValues={formValuesFromItem(item)}
          currency={trip.base_currency}
          submitLabel="Salva modifiche"
          onSubmit={onEdit}
          onCancel={() => setEditing(false)}
        />
      </li>
    );
  }

  return (
    <li
      className={`space-y-2 rounded-xl border p-4 ${needsReschedule ? "border-amber-300 bg-amber-50/50" : "border-slate-200"}`}
    >
      <div className="flex items-start gap-3">
        {item.start_datetime && !compact ? (
          <span className="w-12 shrink-0 pt-0.5 text-sm font-medium tabular-nums text-slate-500">
            {formatWallClockTime(item.start_datetime)}
          </span>
        ) : null}
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-start justify-between gap-2">
            {compact ? <ItemHeading item={item} /> : <ItemHeading item={item} when={formatItemUntil(item)} />}
            <Badge tone={needsReschedule ? "amber" : "slate"}>
              {needsReschedule ? "Da riprogrammare" : CATEGORY_LABELS[item.category]}
            </Badge>
          </div>
          <ItemCost item={item} currency={trip.base_currency} />
        </div>
      </div>
      <PaymentLine item={item} trip={trip} />
      <ParticipationToggle item={item} trip={trip} />
      <FormAlert message={error} />
      {isAdmin ? (
        <div className="flex flex-wrap items-start gap-2 border-t border-slate-100 pt-3">
          {needsReschedule ? (
            <Button pending={confirming} onClick={() => void onReconfirm()}>
              Riconferma
            </Button>
          ) : null}
          <Button variant="secondary" onClick={() => setEditing(true)}>
            {needsReschedule ? "Sposta" : "Modifica"}
          </Button>
          <ConfirmAction
            label="Elimina"
            confirmLabel="Sì, elimina"
            description={`"${item.title}" verrà tolta dall'itinerario. Resterà traccia nello storico.`}
            onConfirm={onDelete}
          />
        </div>
      ) : null}
    </li>
  );
}

export function ItineraryPage() {
  const trip = useTrip();
  const { data: items, isPending, error } = useQuery(itemsQuery(trip.id));
  const isParticipant = trip.my_role !== "VIEWER";

  if (isPending) return <InlineSpinner label="Carico l'itinerario…" />;
  if (error) return <FormAlert message={describeApiError(error)} />;

  const { days, undated, toReschedule } = buildItinerary(items, trip.start_date);
  const empty = days.length === 0 && undated.length === 0 && toReschedule.length === 0;

  return (
    <>
      {toReschedule.length > 0 ? (
        <section
          className="space-y-3 rounded-2xl border border-amber-300 bg-amber-50 p-5"
          aria-labelledby="reschedule-title"
        >
          <h2 id="reschedule-title" className="font-semibold text-amber-900">
            {toReschedule.length === 1 ? "1 tappa da riprogrammare" : `${toReschedule.length} tappe da riprogrammare`}
          </h2>
          <p className="text-sm text-amber-900">
            Le date del viaggio sono cambiate e queste tappe ora cadono fuori.{" "}
            {trip.my_role === "ADMIN"
              ? "Spostale nei nuovi giorni e riconfermale, oppure eliminale."
              : "L'admin del viaggio deve spostarle o eliminarle."}
          </p>
          <ul className="space-y-3">
            {toReschedule.map((item) => (
              <StopCard key={item.id} item={item} trip={trip} compact />
            ))}
          </ul>
        </section>
      ) : null}

      {empty ? (
        <Card title="Itinerario ancora vuoto">
          <p className="text-sm text-slate-600">
            {isParticipant ? (
              <>
                Le proposte confermate compariranno qui, giorno per giorno.{" "}
                <Link to={`/trips/${trip.id}/board`} className="font-medium text-slate-900 underline">
                  Vai alle proposte
                </Link>
              </>
            ) : (
              "Le tappe confermate dal gruppo compariranno qui, giorno per giorno."
            )}
          </p>
        </Card>
      ) : null}

      {days.map((day) => (
        <Card
          key={day.day}
          title={`${day.dayNumber !== null ? `Giorno ${day.dayNumber} · ` : ""}${formatLongDay(day.day)}`}
        >
          {day.stays.length > 0 ? (
            <ul className="flex flex-wrap gap-2" aria-label="Più giorni">
              {day.stays.map((stay) => (
                <li key={stay.id}>
                  <Badge tone="emerald">
                    {CATEGORY_LABELS[stay.category]}: {stay.title}
                  </Badge>
                </li>
              ))}
            </ul>
          ) : null}
          {day.items.length > 0 ? (
            <ul className="space-y-3">
              {day.items.map((item) => (
                <StopCard key={item.id} item={item} trip={trip} />
              ))}
            </ul>
          ) : (
            <p className="text-sm text-slate-500">Giornata libera: nessuna tappa in programma.</p>
          )}
        </Card>
      ))}

      {/* Le tappe di più giorni hanno anche una scheda completa qui, per partecipazione e modifiche */}
      {days.some((day) => day.stays.length > 0) ? (
        <Card title="Alloggi e tappe di più giorni">
          <ul className="space-y-3">
            {uniqueStays(days).map((item) => (
              <StopCard key={item.id} item={item} trip={trip} compact />
            ))}
          </ul>
        </Card>
      ) : null}

      {undated.length > 0 ? (
        <Card title="Senza data">
          <ul className="space-y-3">
            {undated.map((item) => (
              <StopCard key={item.id} item={item} trip={trip} compact />
            ))}
          </ul>
        </Card>
      ) : null}
    </>
  );
}

function uniqueStays(days: ReturnType<typeof buildItinerary>["days"]): TripItem[] {
  const seen = new Map<string, TripItem>();
  for (const day of days) for (const stay of day.stays) seen.set(stay.id, stay);
  return [...seen.values()];
}
