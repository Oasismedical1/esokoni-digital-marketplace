/**
 * Browser-side API client. Every call goes through /api/backend/... on this site, which adds
 * the sign-in from an HttpOnly cookie, so tokens are never visible to JavaScript.
 */
import type { ApiErrorBody } from "@/types/api";

export class ApiError extends Error {
  status: number;
  body: ApiErrorBody | null;
  code?: string;
  constructor(status: number, body: ApiErrorBody | null) {
    super(messageFrom(status, body));
    this.status = status;
    this.body = body;
    this.code = typeof body?.code === "string" ? body.code : undefined;
  }
  /** Field errors for forms: {"price": "Enter a price"} */
  get fields(): Record<string, string> {
    const out: Record<string, string> = {};
    if (!this.body) return out;
    for (const [key, value] of Object.entries(this.body)) {
      if (key === "detail" || key === "code") continue;
      out[key] = Array.isArray(value) ? String(value[0]) : String(value);
    }
    return out;
  }
}

function messageFrom(status: number, body: ApiErrorBody | null): string {
  if (body?.detail) return String(body.detail);
  if (body?.non_field_errors && Array.isArray(body.non_field_errors)) return String(body.non_field_errors[0]);
  if (status === 0 || status === 503) return "ESOKONI is not reachable right now. Check your connection and try again.";
  if (status === 401) return "Please sign in to continue.";
  if (status === 403) return "You do not have permission to do that.";
  if (status === 404) return "Not found.";
  if (status === 429) return "Too many attempts. Please wait a moment.";
  if (status >= 500) return "Something went wrong on our side. Please try again.";
  return "Please check the form and try again.";
}

type Query = Record<string, string | number | boolean | undefined | null | string[]>;

export function toQuery(q?: Query): string {
  if (!q) return "";
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(q)) {
    if (v === undefined || v === null || v === "") continue;
    if (Array.isArray(v)) v.forEach((x) => p.append(k, x));
    else p.set(k, String(v));
  }
  const s = p.toString();
  return s ? `?${s}` : "";
}

async function request<T>(method: string, path: string, body?: unknown, query?: Query): Promise<T> {
  const url = `/api/backend/${path.replace(/^\//, "")}${toQuery(query)}`;
  const init: RequestInit = { method, credentials: "same-origin", headers: { Accept: "application/json" } };
  if (body instanceof FormData) {
    init.body = body; // the browser sets the multipart boundary
  } else if (body !== undefined) {
    (init.headers as Record<string, string>)["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  let res: Response;
  try {
    res = await fetch(url, init);
  } catch {
    throw new ApiError(0, null);
  }
  if (res.status === 204) return undefined as T;
  const data = (await res.json().catch(() => null)) as unknown;
  if (!res.ok) {
    if (res.status === 401 && typeof window !== "undefined") window.dispatchEvent(new Event("esokoni:signed-out"));
    throw new ApiError(res.status, (data as ApiErrorBody) ?? null);
  }
  return data as T;
}

export const api = {
  get: <T>(path: string, query?: Query) => request<T>("GET", path, undefined, query),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body ?? {}),
  patch: <T>(path: string, body: unknown) => request<T>("PATCH", path, body),
  put: <T>(path: string, body: unknown) => request<T>("PUT", path, body),
  delete: <T = void>(path: string) => request<T>("DELETE", path),
  upload: <T>(path: string, form: FormData) => request<T>("POST", path, form),
};
