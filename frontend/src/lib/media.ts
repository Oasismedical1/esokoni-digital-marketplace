import { API_URL } from "./config";

/** Django may write its own address with either name for this computer. */
function prefixes(): string[] {
  const out = new Set([`${API_URL}/media/`]);
  out.add(`${API_URL.replace("://127.0.0.1", "://localhost")}/media/`);
  out.add(`${API_URL.replace("://localhost", "://127.0.0.1")}/media/`);
  return [...out];
}
const PREFIXES = prefixes();

/**
 * Django writes photo addresses as http://127.0.0.1:8000/media/... - an address only this
 * computer understands. They are rewritten to /media/... on this site (next.config.ts passes
 * those on to Django), so phones and tablets on the same Wi-Fi see the photos too.
 */
export function localiseMedia(json: string): string {
  let out = json;
  for (const p of PREFIXES) if (out.includes(p)) out = out.split(p).join("/media/");
  return out;
}
