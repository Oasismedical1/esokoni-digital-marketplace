"use client";

import { Bell, Heart, Menu, MessageCircle, Plus, Search, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

import { Logo } from "@/components/brand/Logo";
import { AccountMenu } from "@/components/navigation/AccountMenu";
import { IconLink } from "@/components/navigation/IconLink";
import { LocationPicker } from "@/components/navigation/LocationPicker";
import { SearchBoxSlot } from "@/components/navigation/SearchBox";
import { buttonClasses } from "@/components/ui";
import { useSession } from "@/hooks/useSession";
import { useUnread } from "@/hooks/useUnread";
import { routes } from "@/lib/routes";

/** ESOKONI header: logo, search, location, saved, messages, alerts, account and Post advert (9.2). */
export function SiteHeader() {
  const { user, ready } = useSession();
  const unread = useUnread();
  const path = usePathname();
  // panels remember the page they were opened on, so they close by themselves after navigating
  const [searchAt, setSearchAt] = useState<string | null>(null);
  const [menuAt, setMenuAt] = useState<string | null>(null);
  const searchOpen = searchAt === path;
  const menuOpen = menuAt === path;
  const setSearchOpen = (fn: (v: boolean) => boolean) => setSearchAt(fn(searchOpen) ? path : null);
  const setMenuOpen = (fn: (v: boolean) => boolean) => setMenuAt(fn(menuOpen) ? path : null);

  return (
    <header className="sticky top-0 z-40 border-b border-line bg-white/95 backdrop-blur supports-[backdrop-filter]:bg-white/85">
      <div className="mx-auto flex h-16 max-w-7xl items-center gap-3 px-4 sm:px-6 lg:px-8">
        <Logo className="shrink-0" />
        <div className="hidden flex-1 items-center gap-2 md:flex">
          <SearchBoxSlot className="max-w-xl" />
          <LocationPicker compact className="hidden lg:inline-flex" />
        </div>
        <nav aria-label="Main" className="ml-auto flex items-center gap-1">
          <button suppressHydrationWarning
            type="button"
            onClick={() => setSearchOpen((v) => !v)}
            aria-label="Search"
            aria-expanded={searchOpen}
            className="grid size-10 place-items-center rounded-control text-navy-800 hover:bg-navy-50 md:hidden"
          >
            <Search className="size-5" />
          </button>
          {user && (
            <>
              <IconLink href={routes.favourites} label="Saved adverts" className="hidden sm:grid">
                <Heart className="size-5" />
              </IconLink>
              <IconLink href={routes.messages} label="Messages" count={unread.messages} className="hidden sm:grid">
                <MessageCircle className="size-5" />
              </IconLink>
              <IconLink href={routes.notifications} label="Notifications" count={unread.notifications}>
                <Bell className="size-5" />
              </IconLink>
              <span className="hidden md:block">
                <AccountMenu />
              </span>
            </>
          )}
          {ready && !user && (
            <span className="hidden items-center gap-1 sm:flex">
              <Link href={routes.login(path)} className="rounded-control px-3 py-2 text-sm font-semibold text-navy-800 hover:bg-navy-50">
                Sign in
              </Link>
              <Link href={routes.register} className="rounded-control px-3 py-2 text-sm font-semibold text-navy-800 hover:bg-navy-50">
                Register
              </Link>
            </span>
          )}
          <span className="hidden sm:inline-flex">
            <Link href={routes.postAd} className={buttonClasses("primary", "sm")}>
              <Plus className="size-4" aria-hidden="true" />
              Post advert
            </Link>
          </span>
          <button suppressHydrationWarning
            type="button"
            onClick={() => setMenuOpen((v) => !v)}
            aria-label={menuOpen ? "Close menu" : "Open menu"}
            aria-expanded={menuOpen}
            className="grid size-10 place-items-center rounded-control text-navy-800 hover:bg-navy-50 md:hidden"
          >
            {menuOpen ? <X className="size-5" /> : <Menu className="size-5" />}
          </button>
        </nav>
      </div>

      {searchOpen && (
        <div className="border-t border-line px-4 py-3 md:hidden">
          <SearchBoxSlot />
          <LocationPicker className="mt-2 w-full [&_select]:w-full [&_select]:max-w-none" />
        </div>
      )}

      {menuOpen && <MobileMenu />}
    </header>
  );
}

function MobileMenu() {
  const { user, signOut } = useSession();
  const link = "block rounded-control px-3 py-3 text-[15px] font-medium hover:bg-navy-50";
  return (
    <nav aria-label="Menu" className="max-h-[70dvh] overflow-y-auto border-t border-line bg-white px-4 py-3 md:hidden">
      {user ? (
        <div className="mb-2 rounded-control bg-surface px-3 py-2">
          <p className="text-sm font-semibold">{user.full_name || user.first_name}</p>
          <p className="text-xs text-muted">{user.email}</p>
        </div>
      ) : (
        <div className="mb-3 grid grid-cols-2 gap-2">
          <Link href={routes.login()} className={buttonClasses("outline", "md")}>
            Sign in
          </Link>
          <Link href={routes.register} className={buttonClasses("secondary", "md")}>
            Register
          </Link>
        </div>
      )}
      <Link href="/categories" className={link}>All categories</Link>
      <Link href={routes.postAd} className={link}>Post an advert</Link>
      {user && (
        <>
          <Link href={routes.dashboard} className={link}>Dashboard</Link>
          <Link href={routes.favourites} className={link}>Saved adverts</Link>
          <Link href={routes.messages} className={link}>Messages</Link>
          <Link href="/settings" className={link}>Account settings</Link>
        </>
      )}
      <Link href="/pages/how-it-works" className={link}>How ESOKONI works</Link>
      <Link href="/pages/safety-tips" className={link}>Safety tips</Link>
      <Link href="/pages/help" className={link}>Help</Link>
      {user && (
        <button suppressHydrationWarning type="button" onClick={() => void signOut()} className={`${link} w-full text-left text-danger`}>
          Sign out
        </button>
      )}
    </nav>
  );
}
