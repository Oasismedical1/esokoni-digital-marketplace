"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useTransition } from "react";

/** Changes search filters in the address bar (so results can be shared and bookmarked). */
export function useFilterNav() {
  const router = useRouter();
  const path = usePathname();
  const params = useSearchParams();
  const [pending, startTransition] = useTransition();

  const apply = useCallback(
    (changes: Record<string, string | null>) => {
      const next = new URLSearchParams(params.toString());
      for (const [k, v] of Object.entries(changes)) {
        if (v === null || v === "") next.delete(k);
        else next.set(k, v);
      }
      next.delete("page"); // new filters start at page 1
      const s = next.toString();
      startTransition(() => router.push(`${path}${s ? `?${s}` : ""}`, { scroll: false }));
    },
    [params, path, router],
  );

  const clear = useCallback(
    (keep: string[] = ["q"]) => {
      const next = new URLSearchParams();
      for (const k of keep) {
        const v = params.get(k);
        if (v) next.set(k, v);
      }
      const s = next.toString();
      startTransition(() => router.push(`${path}${s ? `?${s}` : ""}`, { scroll: false }));
    },
    [params, path, router],
  );

  return { params, apply, clear, pending };
}
