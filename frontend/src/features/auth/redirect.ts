const DEFAULT_TARGET = "/trips";

/** Dove tornare dopo login/registrazione. Solo percorsi interni: niente redirect verso siti esterni. */
export function redirectTarget(state: unknown): string {
  const from = (state as { from?: unknown } | null)?.from;
  if (typeof from !== "string") return DEFAULT_TARGET;
  // "//host" e "/\host" verrebbero interpretati dal browser come un altro sito
  const internal = from.startsWith("/") && !from.startsWith("//") && !from.includes("\\");
  return internal ? from : DEFAULT_TARGET;
}
