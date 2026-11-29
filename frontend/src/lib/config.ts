/**
 * Where things live. Server code talks to Django directly; the browser only ever talks to
 * this Next.js site (/api/backend/...), which adds the sign-in token from an HttpOnly cookie.
 */
export const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000").replace(/\/$/, "");

/** Django base URL, server side only (never sent to the browser). */
export const API_URL = (process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(
  /\/$/,
  "",
);

export const API_PREFIX = "/api/v1";

/** The marketplace currency. One setting, so a later country launch (KES, TZS, RWF) is configuration. */
export const CURRENCY = (process.env.NEXT_PUBLIC_CURRENCY || "UGX").toUpperCase();

export const COOKIE_ACCESS = "esk_access";
export const COOKIE_REFRESH = "esk_refresh";

/** Matches Django SIMPLE_JWT: access 15 minutes, refresh 7 days. */
export const ACCESS_MAX_AGE = 15 * 60;
export const REFRESH_MAX_AGE = 7 * 24 * 60 * 60;

export const IS_PROD = process.env.NODE_ENV === "production";
