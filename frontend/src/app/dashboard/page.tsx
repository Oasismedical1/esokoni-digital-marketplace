"use client";

import { ArrowRight, Bell, Bookmark, CheckCircle2, Clock, Heart, MessageSquareText, Search, ShieldCheck, ShoppingBag, Store } from "lucide-react";
import Link from "next/link";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { useRecentlyViewed, useSummary } from "@/components/dashboard/hooks";
import { ListingCard } from "@/components/listings/ListingCard";
import { useOrdersSummary } from "@/components/orders/useOrdersSummary";
import { Card, Skeleton } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { routes } from "@/lib/routes";

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

export default function DashboardOverview() {
  const { user } = useSession();
  const { data: s, isLoading } = useSummary();
  const { data: recent } = useRecentlyViewed();
  const { data: orders } = useOrdersSummary();
  const missing = s?.account.profile_missing ?? [];
  const unverified = [!s?.account.email_verified && "e-mail", !s?.account.phone_verified && "phone number"].filter(Boolean) as string[];

  const tiles = [
    { label: "Saved adverts", value: s?.favourites, icon: Heart, href: routes.favourites },
    { label: "Saved searches", value: s?.saved_searches, icon: Bookmark, href: "/dashboard/buyer/saved-searches" },
    { label: "Enquiries sent", value: s?.inquiries.sent_as_buyer, icon: MessageSquareText, href: "/dashboard/buyer/enquiries" },
    { label: "Unread notifications", value: s?.unread_notifications, icon: Bell, href: "/notifications" },
    // Stage 9.12: open orders - those you placed plus new ones waiting for you as a seller
    {
      label: orders?.seller_new ? `My orders · ${orders.seller_new} new to answer` : "My orders",
      value: orders ? orders.buyer_open + orders.seller_open : undefined,
      icon: ShoppingBag,
      href: orders?.seller_new ? "/dashboard/seller/orders" : "/dashboard/buyer/orders",
    },
  ];

  return (
    <>
      <PageTitle title={`${greeting()}, ${user?.first_name || "there"}`} text="Everything you are buying and following on ESOKONI, in one place." />

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">
        {tiles.map(({ label, value, icon: Icon, href }) => {
          const body = (
            <>
              <Icon className="size-5 text-emerald-700" aria-hidden="true" />
              <div className="mt-3 text-2xl font-extrabold text-navy-800">{isLoading ? <Skeleton className="h-7 w-10" /> : (value ?? 0).toLocaleString("en-UG")}</div>
              <p className="text-sm text-muted">{label}</p>
            </>
          );
          return href ? (
            <Link key={label} href={href} className="rounded-card border border-line bg-white p-4 shadow-card transition hover:border-emerald-600">
              {body}
            </Link>
          ) : (
            <div key={label} className="rounded-card border border-line bg-white p-4 shadow-card">
              {body}
            </div>
          );
        })}
      </div>

      {(unverified.length > 0 || missing.length > 0) && (
        <div className="mt-5 flex flex-col gap-3 rounded-card border border-gold-200 bg-gold-50 p-5 sm:flex-row sm:items-center">
          <ShieldCheck className="size-8 shrink-0 text-gold-700" aria-hidden="true" />
          <div className="flex-1 text-sm">
            <p className="font-bold text-navy-800">Complete your account</p>
            <p className="text-ink">
              {unverified.length > 0 && <>Confirm your {unverified.join(" and ")}. </>}
              {missing.length > 0 && <>Add your {missing.join(", ")} so buyers and sellers trust you.</>}
            </p>
          </div>
          <div className="flex gap-2">
            {unverified.length > 0 && (
              <Link href="/auth/verify" className="rounded-control bg-navy-800 px-4 py-2 text-sm font-semibold text-white hover:bg-navy-700">Verify</Link>
            )}
            {missing.length > 0 && (
              <Link href="/settings" className="rounded-control border border-navy-200 bg-white px-4 py-2 text-sm font-semibold text-navy-800 hover:bg-navy-50">Edit profile</Link>
            )}
          </div>
        </div>
      )}
      {s && unverified.length === 0 && missing.length === 0 && (
        <p className="mt-5 flex items-center gap-2 text-sm font-semibold text-emerald-700">
          <CheckCircle2 className="size-4" aria-hidden="true" /> Your account is complete and verified.
        </p>
      )}

      {s && s.businesses.length > 0 && (
        <Card className="mt-5 p-5">
          <h2 className="font-bold text-navy-800">Your businesses</h2>
          <ul className="mt-2 flex flex-wrap gap-2">
            {s.businesses.map((b) => (
              <li key={b.id}>
                <Link href={routes.business(b.slug)} className="inline-flex items-center gap-2 rounded-full border border-line px-3 py-1.5 text-sm font-semibold text-navy-800 hover:bg-navy-50">
                  <Store className="size-4" aria-hidden="true" /> {b.name}
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <section className="mt-8">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-lg font-bold text-navy-800">
            <Clock className="size-5 text-muted" aria-hidden="true" /> Recently viewed
          </h2>
          {recent && recent.length > 0 && (
            <Link href="/dashboard/buyer/recently-viewed" className="inline-flex items-center gap-1 text-sm font-semibold text-emerald-700 hover:underline">
              See all <ArrowRight className="size-4" aria-hidden="true" />
            </Link>
          )}
        </div>
        {recent && recent.length > 0 ? (
          <div className="grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-3 xl:grid-cols-4">
            {recent.slice(0, 4).map((item) => (
              <ListingCard key={item.public_reference} item={item} />
            ))}
          </div>
        ) : (
          <Card className="flex flex-col items-center gap-3 p-8 text-center">
            <p className="text-muted">Adverts you open appear here, so you can find them again.</p>
            <Link href={routes.search()} className="inline-flex items-center gap-2 rounded-control bg-emerald-700 px-4 py-2 font-semibold text-white hover:bg-emerald-800">
              <Search className="size-4" aria-hidden="true" /> Start browsing
            </Link>
          </Card>
        )}
      </section>
    </>
  );
}
