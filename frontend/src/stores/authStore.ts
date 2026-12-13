import { create } from "zustand";

export interface AuthUser {
  id: string;
  email: string;
  display_name: string;
  preferred_currency: string;
}

interface AuthState {
  // Access token SOLO in memoria: mai in localStorage/sessionStorage (riduce l'impatto di un XSS).
  // Il refresh token non è mai visibile al JavaScript: vive nel cookie HttpOnly.
  accessToken: string | null;
  user: AuthUser | null;
  setSession: (accessToken: string, user: AuthUser) => void;
  setAccessToken: (accessToken: string | null) => void;
  clearSession: () => void;
}

export const useAuthStore = create<AuthState>()((set) => ({
  accessToken: null,
  user: null,
  setSession: (accessToken, user) => set({ accessToken, user }),
  setAccessToken: (accessToken) => set({ accessToken }),
  clearSession: () => set({ accessToken: null, user: null }),
}));
