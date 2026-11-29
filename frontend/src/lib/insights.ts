/**
 * Advert statistics from the browser (Stage 8C): impressions, WhatsApp/call clicks, shares and
 * banner views. Events are collected and sent together every few seconds (or when the page is
 * left), so a phone sends one small request instead of many. Never blocks or breaks the page.
 */
type Event = { type: "impression" | "whatsapp" | "call" | "share"; ref: string } | { type: "banner_impression" | "banner_click"; banner: number };

const queue: Event[] = [];
const seen = new Set<string>();
let timer: number | undefined;

function flush() {
  window.clearTimeout(timer);
  timer = undefined;
  if (!queue.length) return;
  const body = JSON.stringify({ events: queue.splice(0, 100) });
  try {
    const sent = navigator.sendBeacon?.("/api/backend/insights/events", new Blob([body], { type: "application/json" }));
    if (!sent) void fetch("/api/backend/insights/events", { method: "POST", body, headers: { "Content-Type": "application/json" }, keepalive: true, credentials: "same-origin" });
  } catch {
    /* statistics are best-effort */
  }
  if (queue.length) schedule();
}

function schedule() {
  if (timer === undefined) timer = window.setTimeout(flush, 4000);
}

if (typeof window !== "undefined") {
  document.addEventListener("visibilitychange", () => document.visibilityState === "hidden" && flush());
  window.addEventListener("pagehide", flush);
}

export function track(e: Event) {
  if (typeof window === "undefined") return;
  // an advert or banner shown several times on one page counts once
  if (e.type === "impression" || e.type === "banner_impression") {
    const key = `${window.location.pathname}${window.location.search}|${"ref" in e ? e.ref : e.banner}|${e.type}`;
    if (seen.has(key)) return;
    seen.add(key);
  }
  queue.push(e);
  if (e.type === "impression" || e.type === "banner_impression") schedule();
  else flush(); // clicks: send now, the visitor may be leaving for WhatsApp
}
