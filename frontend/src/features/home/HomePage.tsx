import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router";
import { logout } from "@/features/auth/api";
import { ServiceStatus } from "@/features/system/ServiceStatus";
import { useAuthStore } from "@/stores/authStore";

export function HomePage() {
  const user = useAuthStore((s) => s.user);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [pending, setPending] = useState(false);

  const onLogout = async () => {
    setPending(true);
    try {
      await logout();
    } catch {
      // la sessione locale è comunque chiusa da logout()
    } finally {
      queryClient.clear();
      await navigate("/login", { replace: true });
    }
  };

  return (
    <main className="mx-auto max-w-2xl space-y-6 p-6">
      <header className="flex items-center justify-between">
        <div>
          <p className="text-sm text-slate-500">Travel Budget App</p>
          <h1 className="text-2xl font-semibold tracking-tight">Ciao, {user?.display_name}!</h1>
        </div>
        <button
          type="button"
          onClick={() => void onLogout()}
          disabled={pending}
          className="cursor-pointer rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium hover:bg-slate-100 disabled:opacity-60"
        >
          Esci
        </button>
      </header>

      <section className="rounded-2xl border border-dashed border-slate-300 bg-white p-6 text-center">
        <h2 className="font-medium">I tuoi viaggi</h2>
        <p className="mt-1 text-sm text-slate-500">
          Qui vedrai i viaggi del tuo gruppo. La creazione dei viaggi arriva nel prossimo rilascio.
        </p>
      </section>

      <footer>
        <ServiceStatus />
      </footer>
    </main>
  );
}
