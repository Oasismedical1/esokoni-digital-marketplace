import { CURRENCY } from "@/lib/config";

const ugx = new Intl.NumberFormat("en-UG", { maximumFractionDigits: 0 });

/** 32000000 -> "UGX 32,000,000" */
export function formatMoney(amount: number | string | null | undefined, currency = CURRENCY): string {
  if (amount === null || amount === undefined || amount === "") return "";
  const n = typeof amount === "string" ? Number(amount) : amount;
  return Number.isFinite(n) ? `${currency} ${ugx.format(n)}` : "";
}

/** "5 minutes ago", "Yesterday", "3 days ago", then the date */
export function timeAgo(iso: string | null | undefined, now: Date = new Date()): string {
  if (!iso) return "";
  const then = new Date(iso);
  const s = Math.round((now.getTime() - then.getTime()) / 1000);
  if (s < 60) return "Just now";
  const m = Math.round(s / 60);
  if (m < 60) return `${m} minute${m === 1 ? "" : "s"} ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h} hour${h === 1 ? "" : "s"} ago`;
  const d = Math.round(h / 24);
  if (d === 1) return "Yesterday";
  if (d < 7) return `${d} days ago`;
  return then.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

/** "Toyota Premio 2015, Soroti" -> "toyota-premio-2015-soroti" (for readable addresses) */
export function slugify(text: string): string {
  return text
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[^\w\s-]/g, "")
    .trim()
    .replace(/[\s_-]+/g, "-")
    .slice(0, 80)
    .replace(/-+$/, "");
}
