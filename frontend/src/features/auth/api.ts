import { apiFetch, refreshAccessToken, type TokenResponse } from "@/api/client";
import { type AuthUser, useAuthStore } from "@/stores/authStore";

export interface LoginInput {
  email: string;
  password: string;
}

export interface RegisterInput extends LoginInput {
  display_name: string;
  preferred_currency?: string;
}

export async function login(input: LoginInput): Promise<AuthUser> {
  const data = await apiFetch<TokenResponse>("/auth/login", { method: "POST", json: input });
  useAuthStore.getState().setSession(data.access_token, data.user);
  return data.user;
}

export async function register(input: RegisterInput): Promise<AuthUser> {
  const data = await apiFetch<TokenResponse>("/auth/register", { method: "POST", json: input });
  useAuthStore.getState().setSession(data.access_token, data.user);
  return data.user;
}

export async function logout(): Promise<void> {
  try {
    await apiFetch<void>("/auth/logout", { method: "POST" });
  } finally {
    // Anche se la rete fallisce, la sessione locale va chiusa.
    useAuthStore.getState().clearSession();
  }
}

/** All'avvio: il cookie HttpOnly (se valido) ci ridà access token e profilo. */
export async function restoreSession(): Promise<void> {
  await refreshAccessToken();
}
