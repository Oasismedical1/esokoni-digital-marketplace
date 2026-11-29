"use client";

import { House, MessageCircle, Plus, Search, User } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { CountBadge } from "@/components/navigation/IconLink";
import { useSession } from "@/hooks/useSession";
import { useUnread } from "@/hooks/useUnread";
import { cn } from "@/lib/cn";
import { routes } from "@/lib/routes";

/** Bottom navigation on phones (hidden on tablets and computers). */
export function MobileTabBar() {
  const path = usePathname();
  const { user } = useSession();
  const { messages } = useUnread();
  const tabs = [
    { href: "/", label: "Home", icon: House, active: path === "/" },
    { href: "/search", label: "Search", icon: Search, active: path.startsWith("/search") || path.startsWith("/categories") },
    { href: routes.postAd, label: "Sell", icon: Plus, active: path.startsWith(routes.postAd), main: true },
    { href: routes.messages, label: "Messages", icon: MessageCircle, active: path.startsWith("/messages"), count: messages },
    { href: user ? routes.dashboard : routes.login(), label: user ? "Account" : "Sign in", icon: User, active: path.startsWith("/dashboard") },
  ];
  return (
    <nav aria-label="Quick links" className="fixed inset-x-0 bottom-0 z-40 border-t border-line bg-white pb-[env(safe-area-inset-bottom)] md:hidden">
      <ul className="grid grid-cols-5">
        {tabs.map(({ href, label, icon: Icon, active, main, count }) => (
          <li key={label}>
            <Link href={href} aria-current={active ? "page" : undefined} className={cn("flex h-16 flex-col items-center justify-center gap-0.5 text-[11px] font-medium", active ? "text-emerald-700" : "text-muted")}>
              {main ? (
                <span className="-mt-6 grid size-12 place-items-center rounded-full bg-emerald-700 text-white shadow-lift">
                  <Icon className="size-6" aria-hidden="true" />
                </span>
              ) : (
                <span className="relative">
                  <Icon className="size-5" aria-hidden="true" />
                  <CountBadge n={count ?? 0} />
                </span>
              )}
              {label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}
