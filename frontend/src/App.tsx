import { useEffect } from "react";
import { Navigate, Route, Routes } from "react-router";
import { restoreSession } from "@/features/auth/api";
import { GuestOnly, RequireAuth } from "@/features/auth/guards";
import { LoginPage } from "@/features/auth/LoginPage";
import { RegisterPage } from "@/features/auth/RegisterPage";
import { HomePage } from "@/features/home/HomePage";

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
      <Route element={<RequireAuth />}>
        <Route path="/" element={<HomePage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
