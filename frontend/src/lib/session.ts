import "server-only";

import { API_PREFIX, API_URL, ACCESS_MAX_AGE, COOKIE_ACCESS, COOKIE_REFRESH, IS_PROD, REFRESH_MAX_AGE } from "./config";

export type Tokens = { access: string; refresh?: string };

type CookieOptions = { httpOnly: boolean; secure: boolean; sameSite: "lax"; path: string; maxAge: number };

/** NextResponse.cookies (method syntax keeps it compatible with Next's own cookie type). */
interface CookieWriter {
  set(name: string, value: string, options: CookieOptions): unknown;
  delete(name: string): unknown;
}

const base = { httpOnly: true, secure: IS_PROD, sameSite: "lax" as const, path: "/" };

export function storeTokens(cookies: CookieWriter, tokens: Tokens) {
  cookies.set(COOKIE_ACCESS, tokens.access, { ...base, maxAge: ACCESS_MAX_AGE });
  if (tokens.refresh) cookies.set(COOKIE_REFRESH, tokens.refresh, { ...base, maxAge: REFRESH_MAX_AGE });
}

export function clearTokens(cookies: CookieWriter) {
  cookies.delete(COOKIE_ACCESS);
  cookies.delete(COOKIE_REFRESH);
}

/*
 * Django rotates refresh tokens and blacklists the old one. If several requests try to refresh
 * with the same token at once, only the first would succeed, so concurrent refreshes share one
 * call and its result is remembered for a minute.
 */
const inflight = new Map<string, { at: number; promise: Promise<Tokens | null> }>();

export function refreshTokens(refresh: string): Promise<Tokens | null> {
  const now = Date.now();
  for (const [key, entry] of inflight) if (now - entry.at > 60_000) inflight.delete(key);
  const existing = inflight.get(refresh);
  if (existing) return existing.promise;
  const promise = (async () => {
    try {
      const res = await fetch(`${API_URL}${API_PREFIX}/auth/refresh/`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ refresh }),
        cache: "no-store",
      });
      if (!res.ok) return null;
      const data = (await res.json()) as { access?: string; refresh?: string };
      return data.access ? { access: data.access, refresh: data.refresh } : null;
    } catch {
      return null;
    }
  })();
  inflight.set(refresh, { at: now, promise });
  return promise;
}
