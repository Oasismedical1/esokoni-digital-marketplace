/** Reads the expiry time of a JWT without checking its signature (Django checks that). */
export function jwtExpiresAt(token: string | undefined | null): number | null {
  if (!token) return null;
  const part = token.split(".")[1];
  if (!part) return null;
  try {
    const b64 = part.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(part.length / 4) * 4, "=");
    const json = JSON.parse(atob(b64));
    return typeof json.exp === "number" ? json.exp * 1000 : null;
  } catch {
    return null;
  }
}

/** True when the token is missing or ends within `marginSeconds`. */
export function jwtExpiringSoon(token: string | undefined | null, marginSeconds = 30): boolean {
  const exp = jwtExpiresAt(token);
  return exp === null || exp - Date.now() < marginSeconds * 1000;
}
