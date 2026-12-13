import { formatMoney } from "@/utils/money";
import type { TripItem } from "./api";
import { formatItemWhen } from "./items";

/** Riga del costo: totale e quota a testa, o prezzo a persona. Nulla per i VIEWER. */
export function ItemCost({ item, currency }: { item: TripItem; currency: string }) {
  if (item.estimated_cost_original === null) return null;
  if (item.estimated_cost_original === "0.00") {
    return <p className="text-sm text-slate-500">Costo da definire</p>;
  }
  if (item.pricing_mode === "FIXED_PER_PERSON") {
    return (
      <p className="text-sm text-slate-700">
        <span className="font-medium">{formatMoney(item.estimated_cost_original, currency)}</span> a persona
      </p>
    );
  }
  return (
    <p className="text-sm text-slate-700">
      Totale <span className="font-medium">{formatMoney(item.estimated_cost_original, currency)}</span>
      {item.share_per_person !== null ? (
        <>
          {" · "}≈ <span className="font-medium">{formatMoney(item.share_per_person, currency)}</span> a testa (su{" "}
          {item.participants_count})
        </>
      ) : (
        " · nessun partecipante"
      )}
    </p>
  );
}

/** Titolo (con link esterno se presente), luogo e orario (sostituibile con `when`). */
export function ItemHeading({ item, when = formatItemWhen(item) }: { item: TripItem; when?: string | null }) {
  return (
    <div className="min-w-0">
      <h3 className="font-medium break-words">
        {item.external_url ? (
          <a
            href={item.external_url}
            target="_blank"
            rel="noopener noreferrer"
            className="underline decoration-slate-300 underline-offset-2 hover:decoration-slate-900"
          >
            {item.title}
            <span className="sr-only"> (si apre in una nuova scheda)</span>
          </a>
        ) : (
          item.title
        )}
      </h3>
      {when || item.location_name ? (
        <p className="text-sm text-slate-500">{[when, item.location_name].filter(Boolean).join(" · ")}</p>
      ) : null}
    </div>
  );
}
