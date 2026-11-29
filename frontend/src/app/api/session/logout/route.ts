import { cookies } from "next/headers";
import { NextResponse } from "next/server";

import { API_PREFIX, API_URL, COOKIE_ACCESS, COOKIE_REFRESH } from "@/lib/config";
import { clearTokens } from "@/lib/session";

/** POST /api/session/logout  body (optional): {"device_token": "..."} */
export async function POST(req: Request) {
  const jar = await cookies();
  const refresh = jar.get(COOKIE_REFRESH)?.value;
  const access = jar.get(COOKIE_ACCESS)?.value;
  const extra = await req.json().catch(() => ({}));
  if (refresh) {
    await fetch(`${API_URL}${API_PREFIX}/auth/logout/`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...(access ? { Authorization: `Bearer ${access}` } : {}) },
      body: JSON.stringify({ ...extra, refresh }),
      cache: "no-store",
    }).catch(() => null);
  }
  const res = NextResponse.json({ signed_in: false });
  clearTokens(res.cookies);
  return res;
}
