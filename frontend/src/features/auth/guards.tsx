import { Navigate, Outlet, useLocation } from "react-router";
import { useAuthStore } from "@/stores/authStore";

function FullPageSpinner() {
  return (
    <main className="flex min-h-screen items-center justify-center" aria-busy="true">
      <p className="text-sm text-slate-500">Caricamento…</p>
    </main>
  );
}

/** Pagine riservate: senza sessione si va al login, ricordando dove si voleva andare. */
export function RequireAuth() {
  const status = useAuthStore((s) => s.status);
  const location = useLocation();
  if (status === "unknown") return <FullPageSpinner />;
  if (status === "anonymous") {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  }
  return <Outlet />;
}

/** Login e registrazione: chi ha già una sessione va direttamente all'app. */
export function GuestOnly() {
  const status = useAuthStore((s) => s.status);
  if (status === "unknown") return <FullPageSpinner />;
  if (status === "authenticated") return <Navigate to="/" replace />;
  return <Outlet />;
}
