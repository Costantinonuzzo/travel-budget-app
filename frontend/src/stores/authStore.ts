import { create } from "zustand";

export interface AuthUser {
  id: string;
  email: string;
  display_name: string;
  preferred_currency: string;
}

/** unknown = sessione non ancora verificata (avvio dell'app). */
export type AuthStatus = "unknown" | "authenticated" | "anonymous";

interface AuthState {
  // Access token SOLO in memoria: mai in localStorage/sessionStorage (riduce l'impatto di un XSS).
  // Il refresh token non è mai visibile al JavaScript: vive nel cookie HttpOnly.
  accessToken: string | null;
  user: AuthUser | null;
  status: AuthStatus;
  setSession: (accessToken: string, user: AuthUser) => void;
  setUser: (user: AuthUser) => void;
  clearSession: () => void;
}

export const useAuthStore = create<AuthState>()((set) => ({
  accessToken: null,
  user: null,
  status: "unknown",
  setSession: (accessToken, user) => set({ accessToken, user, status: "authenticated" }),
  setUser: (user) => set({ user }),
  clearSession: () => set({ accessToken: null, user: null, status: "anonymous" }),
}));
