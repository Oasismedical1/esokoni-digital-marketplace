import "server-only";

import { cookies } from "next/headers";

import type { User } from "@/types/api";

import { API_PREFIX, API_URL, COOKIE_ACCESS } from "./config";
import { jwtExpiringSoon } from "./jwt";
import { localiseMedia } from "./media";

export class ServerApiError extends Error {
  status: number;
  body: unknown;
  constructor(status: number, body: unknown) {
    super(`API ${status}`);
    this.status = status;
    this.body = body;
  }
}

type Options = {
  /** send the visitor's sign-in (only for pages that show personal data) */
  auth?: boolean;
  /** seconds to cache public data (Next.js ISR); 0 = always fresh */
  revalidate?: number;
  init?: RequestInit;
};

/**
 * Fetch from Django inside server components and route handlers.
 * Public pages leave `auth` off so they can be cached and indexed by search engines.
 */
export async function serverFetch<T>(path: string, { auth = false, revalidate = 60, init = {} }: Options = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (auth) {
    const access = (await cookies()).get(COOKIE_ACCESS)?.value;
    if (access && !jwtExpiringSoon(access, 5)) headers.set("Authorization", `Bearer ${access}`);
  }
  const url = `${API_URL}${API_PREFIX}${path.startsWith("/") ? path : `/${path}`}`;
  const res = await fetch(url, {
    ...init,
    headers,
    ...(auth || revalidate === 0 ? { cache: "no-store" as const } : { next: { revalidate } }),
  });
  if (!res.ok) throw new ServerApiError(res.status, await res.json().catch(() => null));
  return JSON.parse(localiseMedia(await res.text())) as T;
}

/** The signed-in user, or null. Server components only see a still-valid access token. */
export async function getSession(): Promise<User | null> {
  try {
    const data = await serverFetch<{ user: User }>("/auth/me/", { auth: true });
    return data.user;
  } catch {
    return null;
  }
}
