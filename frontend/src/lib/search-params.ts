/** Only these address-bar keys are passed on to Django's search. */
const KEYS = new Set([
  "q", "category", "listing_type", "condition", "district", "town", "locality", "min_price", "max_price",
  "price_type", "negotiable", "posted", "seller_type", "verified", "featured", "business", "ordering", "page",
]);

export type RawParams = Record<string, string | string[] | undefined>;

export function cleanParams(raw: RawParams, extra: Record<string, string> = {}): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(raw)) {
    const value = Array.isArray(v) ? v[0] : v;
    if (value === undefined || value === "") continue;
    if (KEYS.has(k) || /^attr_[a-z0-9_]+$/.test(k)) out[k] = String(value).slice(0, 200);
  }
  return { ...out, ...extra };
}

export function toQueryString(params: Record<string, string>): string {
  const s = new URLSearchParams(params).toString();
  return s ? `?${s}` : "";
}

/** The filters a visitor has chosen (everything except the words, sort order and page). */
export function activeFilterKeys(params: Record<string, string>): string[] {
  return Object.keys(params).filter((k) => !["q", "ordering", "page", "category"].includes(k));
}
