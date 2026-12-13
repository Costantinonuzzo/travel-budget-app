import { useQuery } from "@tanstack/react-query";
import { fetchReadiness } from "@/api/client";

type Status = "loading" | "ok" | "degraded" | "offline";

const MESSAGES: Record<Status, { title: string; tone: string }> = {
  loading: { title: "Controllo dei servizi…", tone: "text-slate-600" },
  ok: { title: "API e database operativi", tone: "text-emerald-700" },
  degraded: { title: "Database non raggiungibile", tone: "text-amber-700" },
  offline: { title: "Backend non raggiungibile", tone: "text-amber-700" },
};

export function ServiceStatus() {
  const { data, isPending, isError } = useQuery({
    queryKey: ["health", "ready"],
    queryFn: fetchReadiness,
    retry: false,
  });
  const status: Status = isPending ? "loading" : isError ? "offline" : data.status === "ok" ? "ok" : "degraded";
  const message = MESSAGES[status];
  return (
    <p role="status" className={`text-xs ${message.tone}`}>
      {message.title}
    </p>
  );
}
