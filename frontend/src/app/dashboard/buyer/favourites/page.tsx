"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Heart } from "lucide-react";
import { useState } from "react";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { rows, type Favourite } from "@/components/dashboard/hooks";
import { RemovableCard } from "@/components/dashboard/RemovableCard";
import { Button, ButtonLink, EmptyState, Skeleton } from "@/components/ui";
import { useFavouriteRefs } from "@/hooks/useFavourites";
import { useSession } from "@/hooks/useSession";
import { cn } from "@/lib/cn";
import { routes } from "@/lib/routes";
import { api } from "@/services/api";
import type { Paginated } from "@/types/api";

type Group = { category: { id: number; name: string; slug: string }; count: number };

export default function FavouritesPage() {
  const { user } = useSession();
  const qc = useQueryClient();
  const { set } = useFavouriteRefs();
  const [cat, setCat] = useState<number | null>(null);
  const [page, setPage] = useState(1);

  const groups = useQuery({
    queryKey: ["favourites", "groups", user?.id],
    enabled: Boolean(user),
    queryFn: () => api.get<Group[]>("favourites/groups/"),
  });
  const list = useQuery({
    queryKey: ["favourites", "list", user?.id, cat, page],
    enabled: Boolean(user),
    queryFn: () => api.get<Paginated<Favourite>>("favourites/", { page, category: cat ?? undefined }),
  });
  const items = rows<Favourite>(list.data);
  const total = groups.data?.reduce((n, g) => n + g.count, 0) ?? 0;

  async function remove(f: Favourite) {
    await api.delete(`favourites/${f.id}/`).catch(() => undefined);
    set(f.listing.public_reference, false);
    void qc.invalidateQueries({ queryKey: ["favourites"] });
    void qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
  }

  return (
    <>
      <PageTitle title="Saved adverts" text="Tap the heart on any advert to keep it here. We tell you when a saved advert changes price or ends." />
      {groups.data && groups.data.length > 1 && (
        <div className="mb-4 flex flex-wrap gap-2">
          {[{ category: { id: 0, name: "All", slug: "" }, count: total }, ...groups.data].map((g) => {
            const on = (g.category.id || null) === cat;
            return (
              <button
                key={g.category.id}
                type="button"
                onClick={() => {
                  setCat(g.category.id || null);
                  setPage(1);
                }}
                className={cn("rounded-full border px-3 py-1.5 text-sm font-semibold", on ? "border-navy-800 bg-navy-800 text-white" : "border-line bg-white text-navy-800 hover:bg-navy-50")}
              >
                {g.category.name} ({g.count})
              </button>
            );
          })}
        </div>
      )}
      {list.isLoading ? (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="aspect-[3/4]" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          title="No saved adverts yet"
          text="Tap the heart on an advert to save it and find it again quickly."
          action={<ButtonLink href={routes.search()} icon={<Heart className="size-4" />}>Browse adverts</ButtonLink>}
        />
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-3 xl:grid-cols-4">
            {items.map((f) => (
              <RemovableCard key={f.id} item={f.listing} available={f.available} label="Remove from saved" onRemove={() => void remove(f)} />
            ))}
          </div>
          {(list.data?.next || page > 1) && (
            <div className="mt-6 flex justify-center gap-2">
              <Button variant="outline" size="sm" disabled={page === 1} onClick={() => setPage((p) => p - 1)}>Previous</Button>
              <Button variant="outline" size="sm" disabled={!list.data?.next} onClick={() => setPage((p) => p + 1)}>Next</Button>
            </div>
          )}
        </>
      )}
    </>
  );
}
