import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { API_PREFIX, API_URL, COOKIE_ACCESS, COOKIE_REFRESH } from "@/lib/config";
import { jwtExpiringSoon } from "@/lib/jwt";
import { clearTokens, refreshTokens, storeTokens, type Tokens } from "@/lib/session";

/** GET /api/session/me -> {"user": {...}} or {"user": null}. Refreshes the sign-in when needed. */

export async function GET() {
  const jar = await cookies();
  let access = jar.get(COOKIE_ACCESS)?.value;
  const refresh = jar.get(COOKIE_REFRESH)?.value;
  let fresh: Tokens | null = null;
  if (refresh && jwtExpiringSoon(access)) {
    fresh = await refreshTokens(refresh);
    access = fresh?.access;
  }
  let user: unknown = null;
  if (access) {
    const r = await fetch(`${API_URL}${API_PREFIX}/auth/me/`, {
      headers: { Authorization: `Bearer ${access}`, Accept: "application/json" },
      cache: "no-store",
    }).catch(() => null);
    if (r?.ok) user = ((await r.json()) as { user: unknown }).user;
  }
  const res = NextResponse.json({ user, refreshed: Boolean(fresh) }, { headers: { "Cache-Control": "no-store" } });
  if (fresh) storeTokens(res.cookies, fresh);
  else if (!user && refresh && !access) clearTokens(res.cookies);
  return res;
}
