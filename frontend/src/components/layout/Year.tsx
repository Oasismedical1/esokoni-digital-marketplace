"use client";

/** The current year, worked out in the browser (keeps server pages cacheable). */
export function Year() {
  return <span suppressHydrationWarning>{new Date().getFullYear()}</span>;
}
