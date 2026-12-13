import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, Outlet, useNavigate } from "react-router";
import { Button } from "@/components/ui";
import { logout } from "@/features/auth/api";
import { useAuthStore } from "@/stores/authStore";

/** Guscio delle pagine riservate: intestazione con utente ed uscita. */
export function AppLayout() {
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
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-4 px-6 py-3">
          <Link to="/trips" className="font-semibold tracking-tight">
            Travel Budget App
          </Link>
          <div className="flex items-center gap-3">
            <span className="text-sm text-slate-600">{user?.display_name}</span>
            <Button variant="secondary" onClick={() => void onLogout()} pending={pending} className="py-1.5">
              Esci
            </Button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-3xl space-y-6 p-6">
        <Outlet />
      </main>
    </div>
  );
}
