"use client";

import { BarChart3, Bell, Bookmark, CreditCard, MessageCircle, Clock, Flag, Heart, Inbox, LayoutDashboard, Megaphone, MessageSquareText, PackageCheck, PlusCircle, Settings, ShoppingBag, Store } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { BrandLoader } from "@/components/brand/BrandLoader";
import { Container } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { cn } from "@/lib/cn";
import { routes } from "@/lib/routes";

/** Sections of "My ESOKONI". Business, messages and notifications join in later stages. */
export const DASHBOARD_NAV = [
  {
    group: "",
    items: [{ href: "/dashboard", label: "Overview", icon: LayoutDashboard, exact: true }],
  },
  {
    group: "Selling",
    items: [
      { href: "/dashboard/seller", label: "Selling overview", icon: BarChart3, exact: true },
      { href: "/dashboard/seller/adverts", label: "My adverts", icon: Megaphone },
      { href: "/dashboard/seller/enquiries", label: "Enquiries received", icon: Inbox },
      { href: "/dashboard/seller/orders", label: "Orders received", icon: PackageCheck },
      { href: "/post-advertisement", label: "Post an advert", icon: PlusCircle },
    ],
  },
  {
    group: "Business",
    items: [{ href: "/dashboard/business", label: "My businesses", icon: Store }],
  },
  {
    group: "Buying",
    items: [
      { href: "/dashboard/buyer/orders", label: "My orders", icon: ShoppingBag },
      { href: "/dashboard/buyer/favourites", label: "Saved adverts", icon: Heart },
      { href: "/dashboard/buyer/saved-searches", label: "Saved searches", icon: Bookmark },
      { href: "/dashboard/buyer/recently-viewed", label: "Recently viewed", icon: Clock },
      { href: "/dashboard/buyer/enquiries", label: "My enquiries", icon: MessageSquareText },
      { href: "/dashboard/buyer/reports", label: "My reports", icon: Flag },
    ],
  },
  {
    group: "Inbox",
    items: [
      { href: "/messages", label: "Messages", icon: MessageCircle },
      { href: "/notifications", label: "Notifications", icon: Bell },
    ],
  },
  {
    group: "Account",
    items: [
      { href: "/dashboard/billing", label: "Plans & billing", icon: CreditCard },
      { href: "/settings", label: "Account settings", icon: Settings },
    ],
  },
];

/** For signed-in pages: returns the user, or sends the visitor to sign in first. */
export function useRequireUser() {
  const { user, ready } = useSession();
  const router = useRouter();
  const path = usePathname();
  useEffect(() => {
    if (ready && !user) router.replace(routes.login(path));
  }, [ready, user, path, router]);
  return user;
}

/** Signed-in area: sends visitors to sign in, then shows the section menu beside the page. */
export function DashboardShell({ children }: { children: ReactNode }) {
  const user = useRequireUser();
  const path = usePathname();

  if (!user) return <BrandLoader className="min-h-[60dvh]" showLabel={false} />;

  const active = (href: string, exact?: boolean) => (exact ? path === href : path === href || path.startsWith(`${href}/`));

  return (
    <Container className="py-6 pb-28 md:pb-10">
      <div className="grid gap-6 lg:grid-cols-[15rem_minmax(0,1fr)]">
        <nav aria-label="My ESOKONI" className="-mx-4 overflow-x-auto px-4 lg:mx-0 lg:overflow-visible lg:px-0">
          <div className="hidden px-3 pb-3 lg:block">
            <p className="text-xs font-semibold uppercase tracking-wide text-muted">My ESOKONI</p>
            <p className="truncate font-bold text-navy-800">{user.full_name || user.first_name}</p>
          </div>
          <ul className="flex gap-2 lg:flex-col lg:gap-0.5">
            {DASHBOARD_NAV.flatMap(({ group, items }) => [
              ...(group ? [<li key={`g-${group}`} className="hidden px-3 pb-1 pt-4 text-xs font-semibold uppercase tracking-wide text-muted lg:block">{group}</li>] : []),
              ...items.map(({ href, label, icon: Icon, exact }) => {
              const on = active(href, exact);
              return (
                <li key={href} className="shrink-0">
                  <Link
                    href={href}
                    aria-current={on ? "page" : undefined}
                    className={cn(
                      "flex items-center gap-2.5 whitespace-nowrap rounded-full border px-3.5 py-2 text-sm font-semibold transition lg:rounded-control lg:border-0 lg:py-2.5",
                      on ? "border-navy-800 bg-navy-800 text-white" : "border-line bg-white text-navy-800 hover:bg-navy-50",
                    )}
                  >
                    <Icon className="size-4" aria-hidden="true" />
                    {label}
                  </Link>
                </li>
              );
            }),
            ])}
          </ul>
        </nav>
        <div className="min-w-0">{children}</div>
      </div>
    </Container>
  );
}

export function PageTitle({ title, text, action }: { title: string; text?: string; action?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-extrabold text-navy-800">{title}</h1>
        {text && <p className="mt-1 text-sm text-muted">{text}</p>}
      </div>
      {action}
    </div>
  );
}
