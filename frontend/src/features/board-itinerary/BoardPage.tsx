import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, Navigate } from "react-router";
import { describeApiError } from "@/api/errors";
import { Button, Card, FormAlert, InlineSpinner } from "@/components/ui";
import { useTrip } from "@/features/trips/tripContext";
import { createItem, ITEM_CATEGORIES, itemsQuery } from "./api";
import { useItemsCache } from "./cache";
import { ItemForm } from "./ItemForm";
import { compareProposals } from "./items";
import { CATEGORY_LABELS } from "./labels";
import { ProposalCard } from "./ProposalCard";
import { EMPTY_ITEM_FORM, type ItemFormValues } from "./schemas";

export function BoardPage() {
  const trip = useTrip();
  const { data: items, isPending, error } = useQuery(itemsQuery(trip.id));
  const cache = useItemsCache(trip.id);
  const [adding, setAdding] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  // I VIEWER vedono solo l'itinerario confermato
  if (trip.my_role === "VIEWER") return <Navigate to={`/trips/${trip.id}/itinerary`} replace />;

  const onCreate = async (values: ItemFormValues) => {
    cache.upsert(await createItem(trip.id, values));
    setAdding(false);
    setNotice(null);
  };

  const proposals = (items ?? []).filter((item) => item.status === "PROPOSAL");
  const groups = ITEM_CATEGORIES.map((category) => ({
    category,
    items: proposals.filter((item) => item.category === category).sort(compareProposals),
  })).filter((group) => group.items.length > 0);

  return (
    <>
      <Card
        title="Nuova proposta"
        actions={
          adding ? null : (
            <Button onClick={() => setAdding(true)} className="py-1.5">
              Proponi qualcosa
            </Button>
          )
        }
      >
        {adding ? (
          <ItemForm
            defaultValues={EMPTY_ITEM_FORM}
            currency={trip.base_currency}
            submitLabel="Aggiungi proposta"
            onSubmit={onCreate}
            onCancel={() => setAdding(false)}
          />
        ) : (
          <p className="text-sm text-slate-600">
            Volo, alloggio, una cena o un'escursione: proponila, il gruppo vota e{" "}
            {trip.my_role === "ADMIN" ? "tu decidi" : "l'admin decide"} cosa entra nell'itinerario.
          </p>
        )}
      </Card>

      <FormAlert message={notice} tone="success" />
      {isPending ? <InlineSpinner label="Carico le proposte…" /> : null}
      {error ? <FormAlert message={describeApiError(error)} /> : null}

      {items && groups.length === 0 ? (
        <Card title="Ancora nessuna proposta">
          <p className="text-sm text-slate-600">
            La lavagna è vuota. Aggiungi la prima proposta: gli altri potranno votarla subito.
          </p>
        </Card>
      ) : null}

      {groups.map((group) => (
        <Card key={group.category} title={`${CATEGORY_LABELS[group.category]} (${group.items.length})`}>
          <ul className="space-y-3">
            {group.items.map((item) => (
              <ProposalCard
                key={item.id}
                item={item}
                trip={trip}
                onConfirmed={(confirmed) => setNotice(`"${confirmed.title}" è stata aggiunta all'itinerario.`)}
              />
            ))}
          </ul>
        </Card>
      ))}

      {items && items.some((item) => item.status !== "PROPOSAL") ? (
        <p className="text-center text-sm text-slate-500">
          Le proposte confermate sono nell'
          <Link to={`/trips/${trip.id}/itinerary`} className="font-medium text-slate-900 underline">
            itinerario
          </Link>
          .
        </p>
      ) : null}
    </>
  );
}
