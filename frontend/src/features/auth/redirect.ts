/** Dove tornare dopo login/registrazione. Solo percorsi interni: niente redirect verso siti esterni. */
export function redirectTarget(state: unknown): string {
  const from = (state as { from?: unknown } | null)?.from;
  return typeof from === "string" && from.startsWith("/") && !from.startsWith("//") ? from : "/";
}
