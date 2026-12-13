import { useState } from "react";
import { describeApiError } from "@/api/errors";
import { Badge, Button, FormAlert } from "@/components/ui";
import type { TripDetail } from "@/features/trips/api";
import { ConfirmAction } from "@/features/trips/ConfirmAction";
import { useAuthStore } from "@/stores/authStore";
import { confirmItem, deleteItem, type TripItem, updateItem, VOTE_VALUES, type VoteValue, voteItem } from "./api";
import { formValuesFromItem, useItemsCache } from "./cache";
import { ItemCost, ItemHeading } from "./ItemDetails";
import { ItemForm } from "./ItemForm";
import { ITEM_ERROR_MESSAGES, VOTE_LABELS } from "./labels";
import type { ItemFormValues } from "./schemas";

const VOTE_COUNT_KEY = {
  APPROVE: "approve",
  NEUTRAL: "neutral",
  OPPOSE: "oppose",
} as const;
const VOTE_PRESSED = {
  APPROVE: "border-emerald-600 bg-emerald-50 text-emerald-800",
  NEUTRAL: "border-slate-600 bg-slate-100 text-slate-900",
  OPPOSE: "border-red-600 bg-red-50 text-red-800",
} as const;

interface ProposalCardProps {
  item: TripItem;
  trip: TripDetail;
  onConfirmed: (item: TripItem) => void;
}

export function ProposalCard({ item, trip, onConfirmed }: ProposalCardProps) {
  const userId = useAuthStore((s) => s.user?.id);
  const cache = useItemsCache(trip.id);
  const [editing, setEditing] = useState(false);
  const [pendingVote, setPendingVote] = useState<VoteValue | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const isAdmin = trip.my_role === "ADMIN";
  const canDelete = isAdmin || item.created_by === userId;

  const run = async (action: () => Promise<void>) => {
    setError(null);
    try {
      await action();
    } catch (err) {
      setError(describeApiError(err, ITEM_ERROR_MESSAGES));
      void cache.refresh();
    }
  };

  const onVote = (vote: VoteValue) =>
    run(async () => {
      setPendingVote(vote);
      try {
        cache.upsert(await voteItem(trip.id, item.id, vote));
      } finally {
        setPendingVote(null);
      }
    });

  const onConfirm = () =>
    run(async () => {
      setConfirming(true);
      try {
        const confirmed = await confirmItem(trip.id, item.id);
        cache.upsert(confirmed);
        onConfirmed(confirmed);
      } finally {
        setConfirming(false);
      }
    });

  const onDelete = () =>
    run(async () => {
      await deleteItem(trip.id, item.id);
      cache.remove(item.id);
    });

  const onEdit = async (values: ItemFormValues) => {
    cache.upsert(await updateItem(trip.id, item.id, values));
    setEditing(false);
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
    <li className="space-y-3 rounded-xl border border-slate-200 p-4">
      <div className="flex items-start justify-between gap-3">
        <ItemHeading item={item} />
        {item.my_vote === null ? <Badge tone="amber">Da votare</Badge> : null}
      </div>
      <ItemCost item={item} currency={trip.base_currency} />
      <p className="text-xs text-slate-500">Proposta da {item.created_by_name}</p>

      {item.votes ? (
        <div role="group" aria-label={`Il tuo voto su ${item.title}`} className="flex flex-wrap gap-2">
          {VOTE_VALUES.map((vote) => {
            const pressed = item.my_vote === vote;
            return (
              <button
                key={vote}
                type="button"
                aria-pressed={pressed}
                disabled={pendingVote !== null}
                onClick={() => void onVote(vote)}
                className={`cursor-pointer rounded-full border px-3 py-1 text-sm transition disabled:cursor-wait disabled:opacity-60 ${
                  pressed ? VOTE_PRESSED[vote] : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                {VOTE_LABELS[vote]} <span className="tabular-nums">{item.votes?.[VOTE_COUNT_KEY[vote]]}</span>
              </button>
            );
          })}
        </div>
      ) : null}

      <FormAlert message={error} />
      <div className="flex flex-wrap items-start gap-2 border-t border-slate-100 pt-3">
        {isAdmin ? (
          <Button pending={confirming} onClick={() => void onConfirm()}>
            Conferma nell'itinerario
          </Button>
        ) : null}
        <Button variant="secondary" onClick={() => setEditing(true)}>
          Modifica
        </Button>
        {canDelete ? (
          <ConfirmAction
            label="Elimina"
            confirmLabel="Sì, elimina"
            description={`"${item.title}" e i suoi voti verranno eliminati.`}
            onConfirm={onDelete}
          />
        ) : null}
      </div>
    </li>
  );
}
