import { lazy, Suspense, useEffect } from "react";
import { Navigate, Route, Routes } from "react-router";
import { AppLayout } from "@/components/AppLayout";
import { InlineSpinner } from "@/components/ui";
import { restoreSession } from "@/features/auth/api";
import { GuestOnly, RequireAuth } from "@/features/auth/guards";
import { LoginPage } from "@/features/auth/LoginPage";
import { RegisterPage } from "@/features/auth/RegisterPage";
import { CreateTripPage } from "@/features/trips/CreateTripPage";
import { InvitePage } from "@/features/trips/InvitePage";
import { TripPage } from "@/features/trips/TripPage";
import { TripShell } from "@/features/trips/TripShell";
import { TripsPage } from "@/features/trips/TripsPage";

// Lavagna, itinerario e spese si scaricano solo quando servono: il primo caricamento resta leggero
const BoardPage = lazy(() => import("@/features/board-itinerary/BoardPage").then((m) => ({ default: m.BoardPage })));
const ItineraryPage = lazy(() =>
  import("@/features/board-itinerary/ItineraryPage").then((m) => ({ default: m.ItineraryPage })),
);
const ExpensesPage = lazy(() => import("@/features/expenses/ExpensesPage").then((m) => ({ default: m.ExpensesPage })));
const pageFallback = <InlineSpinner />;

export default function App() {
  useEffect(() => {
    // Ripristina la sessione dal cookie HttpOnly dopo un ricaricamento della pagina
    void restoreSession();
  }, []);

  return (
    <Routes>
      <Route element={<GuestOnly />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
      </Route>
      {/* Pubblica: anteprima per chi non ha ancora un account, ingresso per chi ce l'ha */}
      <Route path="/invites/:inviteCode" element={<InvitePage />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          <Route path="/trips" element={<TripsPage />} />
          <Route path="/trips/new" element={<CreateTripPage />} />
          <Route path="/trips/:tripId" element={<TripShell />}>
            <Route index element={<TripPage />} />
            <Route
              path="board"
              element={
                <Suspense fallback={pageFallback}>
                  <BoardPage />
                </Suspense>
              }
            />
            <Route
              path="itinerary"
              element={
                <Suspense fallback={pageFallback}>
                  <ItineraryPage />
                </Suspense>
              }
            />
            <Route
              path="expenses"
              element={
                <Suspense fallback={pageFallback}>
                  <ExpensesPage />
                </Suspense>
              }
            />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/trips" replace />} />
    </Routes>
  );
}
