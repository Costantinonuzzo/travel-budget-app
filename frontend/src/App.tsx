import { useEffect } from "react";
import { Navigate, Route, Routes } from "react-router";
import { AppLayout } from "@/components/AppLayout";
import { restoreSession } from "@/features/auth/api";
import { BoardPage } from "@/features/board-itinerary/BoardPage";
import { ItineraryPage } from "@/features/board-itinerary/ItineraryPage";
import { GuestOnly, RequireAuth } from "@/features/auth/guards";
import { LoginPage } from "@/features/auth/LoginPage";
import { RegisterPage } from "@/features/auth/RegisterPage";
import { CreateTripPage } from "@/features/trips/CreateTripPage";
import { InvitePage } from "@/features/trips/InvitePage";
import { TripPage } from "@/features/trips/TripPage";
import { TripShell } from "@/features/trips/TripShell";
import { TripsPage } from "@/features/trips/TripsPage";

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
            <Route path="board" element={<BoardPage />} />
            <Route path="itinerary" element={<ItineraryPage />} />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/trips" replace />} />
    </Routes>
  );
}
