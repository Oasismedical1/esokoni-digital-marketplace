/** Remembers, for the next page, that someone has just signed in or registered (for the welcome). */
const KEY = "esokoni:welcome";
export type Welcome = { name: string; kind: "login" | "register" };

export function queueWelcome(w: Welcome) {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(w));
  } catch {
    /* private mode: no welcome, nothing breaks */
  }
}

export function takeWelcome(): Welcome | null {
  try {
    const raw = sessionStorage.getItem(KEY);
    if (!raw) return null;
    sessionStorage.removeItem(KEY);
    return JSON.parse(raw) as Welcome;
  } catch {
    return null;
  }
}
