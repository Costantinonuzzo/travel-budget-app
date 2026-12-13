import { useQuery } from "@tanstack/react-query";
import { fetchReadiness } from "@/api/client";

type Status = "loading" | "ok" | "degraded" | "offline";

const MESSAGES: Record<Status, { title: string; detail: string; tone: string }> = {
  loading: { title: "Controllo dei servizi…", detail: "", tone: "text-slate-600" },
  ok: {
    title: "Ambiente locale pronto",
    detail: "API operativa · PostgreSQL connesso",
    tone: "text-emerald-700",
  },
  degraded: {
    title: "Database non raggiungibile",
    detail: "Avvia PostgreSQL con: docker compose up -d",
    tone: "text-amber-700",
  },
  offline: {
    title: "Backend non raggiungibile",
    detail: "Avvia l'API con: uv run uvicorn app.main:app --reload",
    tone: "text-amber-700",
  },
};

export default function App() {
  const { data, isPending, isError, isFetching, refetch } = useQuery({
    queryKey: ["health", "ready"],
    queryFn: fetchReadiness,
    retry: false,
  });

  const status: Status = isPending
    ? "loading"
    : isError
      ? "offline"
      : data.status === "ok"
        ? "ok"
        : "degraded";
  const message = MESSAGES[status];

  return (
    <main className="flex min-h-screen items-center justify-center p-6">
      <div className="w-full max-w-md space-y-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div>
          <span className="inline-block rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600">
            v0.1 · Fondamenta
          </span>
          <h1 className="mt-3 text-2xl font-semibold tracking-tight">Travel Budget App</h1>
          <p className="mt-1 text-sm text-slate-500">
            Verifica del collegamento tra frontend, API e database.
          </p>
        </div>

        <div role="status" className={`rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm ${message.tone}`}>
          <p className="font-semibold">{message.title}</p>
          {message.detail && <p className="mt-0.5 opacity-90">{message.detail}</p>}
        </div>

        <button
          type="button"
          onClick={() => void refetch()}
          disabled={isFetching}
          className="w-full cursor-pointer rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-slate-800 disabled:opacity-60"
        >
          {isFetching ? "Controllo in corso…" : "Ricontrolla"}
        </button>
      </div>
    </main>
  );
}
