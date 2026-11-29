"use client";

import { useQuery } from "@tanstack/react-query";

import { ListingGrid } from "@/components/listings/ListingCard";
import { useSession } from "@/hooks/useSession";
import { api } from "@/services/api";
import type { HomeData } from "@/types/api";

import { Section } from "./Section";

/**
 * The homepage itself is the same for everyone (fast, cached). For signed-in visitors this part
 * asks Django for their own picks and recently viewed adverts.
 */
export function ForYou() {
  const { user } = useSession();
  const { data } = useQuery({
    queryKey: ["home-personal", user?.id],
    enabled: Boolean(user),
    staleTime: 5 * 60_000,
    queryFn: () => api.get<HomeData>("marketplace/home/"),
  });
  if (!user || !data) return null;
  return (
    <>
      {data.recommended.length > 0 && (
        <Section title={`Picked for you, ${user.first_name || "friend"}`} subtitle="Based on what you browse and save">
          <ListingGrid items={data.recommended.slice(0, 8)} />
        </Section>
      )}
      {data.recently_viewed.length > 0 && (
        <Section title="Recently viewed" href="/dashboard/buyer/recently-viewed">
          <ListingGrid items={data.recently_viewed.slice(0, 4)} />
        </Section>
      )}
    </>
  );
}
