"use client";

import { Heart } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { useFavouriteRefs } from "@/hooks/useFavourites";
import { useSession } from "@/hooks/useSession";
import { cn } from "@/lib/cn";
import { routes } from "@/lib/routes";
import { api } from "@/services/api";

export function FavouriteButton({ reference, className }: { reference: string; className?: string }) {
  const { user } = useSession();
  const { refs, set } = useFavouriteRefs();
  const qc = useQueryClient();
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  const path = usePathname();
  const saved = refs.has(reference);

  async function toggle(e: React.MouseEvent) {
    e.preventDefault();
    e.stopPropagation();
    if (!user) {
      router.push(routes.login(path));
      return;
    }
    setBusy(true);
    set(reference, !saved); // show the change at once
    try {
      // POST saves, DELETE removes (Django keeps the two apart so a double tap never undoes a save)
      const res = saved
        ? await api.delete<{ saved: boolean }>(`listings/${reference}/favourite/`)
        : await api.post<{ saved: boolean }>(`listings/${reference}/favourite/`);
      set(reference, res?.saved ?? !saved);
      void qc.invalidateQueries({ queryKey: ["favourites"] });
    } catch {
      set(reference, saved);
    } finally {
      setBusy(false);
    }
  }

  return (
    <button suppressHydrationWarning
      type="button"
      onClick={toggle}
      disabled={busy}
      aria-pressed={saved}
      aria-label={saved ? "Remove from saved adverts" : "Save this advert"}
      className={cn(
        "grid size-9 place-items-center rounded-full bg-white/95 shadow-card transition hover:scale-105",
        saved ? "text-danger" : "text-navy-800",
        className,
      )}
    >
      <Heart className={cn("size-[18px]", saved && "fill-current")} />
    </button>
  );
}
