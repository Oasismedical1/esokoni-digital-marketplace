/**
 * The browser's only door to Django: /api/backend/<path> -> {API_URL}/api/v1/<path>/
 *
 * - adds the access token from the HttpOnly cookie (JavaScript in the page never sees tokens);
 * - refreshes it when it is about to expire, and retries once after a 401;
 * - when Django answers with new tokens (login, register, two-factor verify) they are moved into
 *   cookies and removed from the answer;
 * - passes files (photos, video, receipts, CSV/Excel exports) through untouched.
 */
import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

import { API_PREFIX, API_URL, COOKIE_ACCESS, COOKIE_REFRESH } from "@/lib/config";
import { jwtExpiringSoon } from "@/lib/jwt";
import { localiseMedia } from "@/lib/media";
import { clearTokens, refreshTokens, storeTokens, type Tokens } from "@/lib/session";

const PASS_REQUEST_HEADERS = ["content-type", "accept", "accept-language", "user-agent", "if-none-match"];
const PASS_RESPONSE_HEADERS = ["content-type", "content-disposition", "cache-control", "etag", "retry-after"];

function targetUrl(req: NextRequest): string {
  let path = req.nextUrl.pathname.replace(/^\/api\/backend\/?/, "");
  const last = path.split("/").pop() || "";
  if (path && !path.endsWith("/") && !last.includes(".")) path += "/"; // Django wants the trailing slash
  return `${API_URL}${API_PREFIX}/${path}${req.nextUrl.search}`;
}

/** Two-factor answers replace the sign-in; Django retires the old one when it is sent along. */
const SENDS_REFRESH = /^auth\/2fa\/(verify|setup\/confirm)\/?$/;

async function forward(req: NextRequest, body: ArrayBuffer | string | undefined, access: string | undefined) {
  const headers = new Headers();
  for (const name of PASS_REQUEST_HEADERS) {
    const v = req.headers.get(name);
    if (v) headers.set(name, v);
  }
  // Cloudflare puts the visitor's real address in cf-connecting-ip; use it first.
  const ip = req.headers.get("cf-connecting-ip") || req.headers.get("x-forwarded-for")?.split(",")[0].trim() || req.headers.get("x-real-ip");
  if (ip) headers.set("x-forwarded-for", ip);
  if (access) headers.set("authorization", `Bearer ${access}`);
  return fetch(targetUrl(req), { method: req.method, headers, body, cache: "no-store", redirect: "manual" });
}

async function handle(req: NextRequest) {
  const jar = await cookies();
  let access = jar.get(COOKIE_ACCESS)?.value;
  const refresh = jar.get(COOKIE_REFRESH)?.value;
  let newTokens: Tokens | null = null;

  if (refresh && jwtExpiringSoon(access)) {
    newTokens = await refreshTokens(refresh);
    access = newTokens?.access;
  }

  let body: ArrayBuffer | string | undefined = ["GET", "HEAD"].includes(req.method) ? undefined : await req.arrayBuffer();
  const path = req.nextUrl.pathname.replace(/^\/api\/backend\/?/, "");
  const current = newTokens?.refresh || refresh;
  if (body !== undefined && current && SENDS_REFRESH.test(path)) {
    try {
      const text = new TextDecoder().decode(body as ArrayBuffer);
      body = JSON.stringify({ ...(text ? JSON.parse(text) : {}), refresh: current });
    } catch {
      /* not JSON: send as it came */
    }
  }
  let upstream: Response;
  try {
    upstream = await forward(req, body, access);
    if (upstream.status === 401 && refresh && !newTokens) {
      newTokens = await refreshTokens(refresh);
      if (newTokens) upstream = await forward(req, body, newTokens.access);
    }
  } catch {
    return NextResponse.json(
      { detail: "ESOKONI is not reachable right now. Please try again in a moment.", code: "backend_unreachable" },
      { status: 503 },
    );
  }

  const type = upstream.headers.get("content-type") || "";
  let response: NextResponse;
  if (type.includes("application/json")) {
    let data: unknown = null;
    if (upstream.status !== 204) {
      try {
        data = JSON.parse(localiseMedia(await upstream.text()));
      } catch {
        data = null;
      }
    }
    if (data && typeof data === "object" && "access" in data && "refresh" in data) {
      const { access: a, refresh: r, ...rest } = data as Record<string, unknown> & { access: string; refresh: string };
      newTokens = { access: a, refresh: r };
      response = NextResponse.json({ ...rest, signed_in: true }, { status: upstream.status });
    } else {
      response = new NextResponse(data === null ? null : JSON.stringify(data), { status: upstream.status });
    }
  } else {
    response = new NextResponse(upstream.body, { status: upstream.status });
  }
  for (const name of PASS_RESPONSE_HEADERS) {
    const v = upstream.headers.get(name);
    if (v) response.headers.set(name, v);
  }

  if (newTokens) storeTokens(response.cookies, newTokens);
  else if (refresh && upstream.status === 401) clearTokens(response.cookies); // the session has ended
  return response;
}

export const GET = handle;
export const POST = handle;
export const PUT = handle;
export const PATCH = handle;
export const DELETE = handle;
