/** Only follow "next" links back into ESOKONI, never to another website. */
export function safeNext(next: string | null | undefined, fallback = "/dashboard"): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\") || next.startsWith("/auth/")) return fallback;
  return next;
}
