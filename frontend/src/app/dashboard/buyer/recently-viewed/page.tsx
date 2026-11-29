"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Search } from "lucide-react";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { useRecentlyViewed } from "@/components/dashboard/hooks";
import { RemovableCard } from "@/components/dashboard/RemovableCard";
import { Button, ButtonLink, EmptyState, Skeleton } from "@/components/ui";
import { routes } from "@/lib/routes";
import { api } from "@/services/api";

export default function RecentlyViewedPage() {
  const qc = useQueryClient();
  const { data, isLoading } = useRecentlyViewed();
  const refresh = () => qc.invalidateQueries({ queryKey: ["recently-viewed"] });

  return (
    <>
      <PageTitle
        title="Recently viewed"
        text="The last 50 adverts you opened. Only you can see this list."
        action={
          data && data.length > 0 ? (
            <Button
              variant="ghost"
              size="sm"
              onClick={async () => {
                if (!window.confirm("Clear your whole viewing history?")) return;
                await api.delete("buyers/recently-viewed/").catch(() => undefined);
                void refresh();
              }}
            >
              Clear history
            </Button>
          ) : undefined
        }
      />
      {isLoading ? (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="aspect-[3/4]" />
          ))}
        </div>
      ) : !data || data.length === 0 ? (
        <EmptyState
          title="Nothing here yet"
          text="Adverts you open will appear here."
          action={<ButtonLink href={routes.search()} icon={<Search className="size-4" />}>Browse adverts</ButtonLink>}
        />
      ) : (
        <div className="grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-3 xl:grid-cols-4">
          {data.map((item) => (
            <RemovableCard
              key={item.public_reference}
              item={item}
              label="Remove from history"
              onRemove={async () => {
                await api.delete(`buyers/recently-viewed/${item.public_reference}/`).catch(() => undefined);
                void refresh();
              }}
            />
          ))}
        </div>
      )}
    </>
  );
}
