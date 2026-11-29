"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";

import { useSession } from "@/hooks/useSession";
import { api } from "@/services/api";
import type { ListingCard, Paginated } from "@/types/api";

type Fav = { id: number; listing: ListingCard; available: boolean };

/** References of the adverts the signed-in user has saved (heart icons). */
export function useFavouriteRefs() {
  const { user } = useSession();
  const qc = useQueryClient();
  const query = useQuery({
    queryKey: ["favourite-refs", user?.id],
    enabled: Boolean(user),
    staleTime: 60_000,
    queryFn: async () => {
      const data = await api.get<Paginated<Fav> | Fav[]>("favourites/");
      const rows = Array.isArray(data) ? data : data.results;
      return new Set(rows.map((f) => f.listing.public_reference));
    },
  });
  const set = (ref: string, saved: boolean) =>
    qc.setQueryData<Set<string>>(["favourite-refs", user?.id], (old) => {
      const next = new Set(old ?? []);
      if (saved) next.add(ref);
      else next.delete(ref);
      return next;
    });
  return { refs: query.data ?? new Set<string>(), set };
}
