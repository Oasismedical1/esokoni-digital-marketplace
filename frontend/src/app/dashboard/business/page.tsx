"use client";

import { useQuery } from "@tanstack/react-query";
import { BadgeCheck, Plus, Store } from "lucide-react";
import Link from "next/link";

import { BUSINESS_STATUS, type Business } from "@/components/business/types";
import { PageTitle } from "@/components/dashboard/DashboardShell";
import { Badge, ButtonLink, EmptyState, Skeleton } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { api } from "@/services/api";

const ROLE_NAME: Record<string, string> = { owner: "Owner", admin: "Business admin", manager: "Manager", listing_manager: "Listing manager", viewer: "Viewer" };

export default function MyBusinesses() {
  const { user } = useSession();
  const { data, isLoading } = useQuery({ queryKey: ["my-businesses", user?.id], enabled: Boolean(user), queryFn: () => api.get<Business[]>("businesses/my/") });

  return (
    <>
      <PageTitle
        title="My businesses"
        text="A storefront page for your shop, dealership or agency, with your team and verification."
        action={<ButtonLink href="/dashboard/business/new" icon={<Plus className="size-4" />}>Create a business</ButtonLink>}
      />
      {isLoading ? (
        <Skeleton className="h-32" />
      ) : !data?.length ? (
        <EmptyState
          title="No business yet"
          text="Create a free storefront: your logo, contacts and all your adverts on one page. Verified businesses get a green badge."
          action={<ButtonLink href="/dashboard/business/new" icon={<Store className="size-4" />}>Create a business</ButtonLink>}
        />
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2">
          {(data as Business[]).map((b: Business) => (
            <li key={b.id}>
              <Link href={`/dashboard/business/${b.id}`} className="flex gap-3 rounded-card border border-line bg-white p-4 shadow-card hover:border-emerald-600">
                {b.logo ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={b.logo} alt="" className="size-14 rounded-control object-cover ring-1 ring-line" />
                ) : (
                  <span className="grid size-14 place-items-center rounded-control bg-navy-800 text-white"><Store className="size-6" aria-hidden="true" /></span>
                )}
                <span className="min-w-0 flex-1">
                  <span className="flex items-center gap-1 font-bold text-navy-800">
                    <span className="truncate">{b.name}</span>
                    {b.verified && <BadgeCheck className="size-4 text-emerald-700" aria-label="Verified" />}
                  </span>
                  <span className="block text-sm text-muted">{ROLE_NAME[b.my_role ?? "owner"]} · {b.listings_count} live adverts</span>
                  <span className="mt-1 block"><Badge tone={BUSINESS_STATUS[b.status]?.tone ?? "neutral"}>{BUSINESS_STATUS[b.status]?.label ?? b.status}</Badge></span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
