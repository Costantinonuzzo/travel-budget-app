import type { UseFormRegisterReturn } from "react-hook-form";

const OPTIONS = [
  { value: "CONFIRMED", title: "Confermato", text: "Ci sono: contate su di me per quote e budget." },
  { value: "MAYBE", title: "In forse", text: "Seguo l'organizzazione senza falsare i conti." },
] as const;

/** Scelta tra Confermato e In forse, come due schede selezionabili. */
export function StatusChoice({ register }: { register: UseFormRegisterReturn }) {
  return (
    <fieldset className="space-y-2">
      <legend className="text-sm font-medium text-slate-700">Partecipazione</legend>
      <div className="grid gap-2 sm:grid-cols-2">
        {OPTIONS.map((option) => (
          <label
            key={option.value}
            className="flex cursor-pointer gap-3 rounded-xl border border-slate-300 p-3 has-checked:border-slate-900 has-checked:bg-slate-50"
          >
            <input type="radio" value={option.value} className="mt-1" {...register} />
            <span>
              <span className="block text-sm font-medium">{option.title}</span>
              <span className="block text-xs text-slate-500">{option.text}</span>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
