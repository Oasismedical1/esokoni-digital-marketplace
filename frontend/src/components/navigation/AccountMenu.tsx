"use client";

import { ChevronDown, LayoutDashboard, LogOut, Megaphone, Settings, Store, User } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { useSession } from "@/hooks/useSession";
import { routes } from "@/lib/routes";

export function AccountMenu() {
  const { user, signOut } = useSession();
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const close = (e: MouseEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false);
    };
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", esc);
    };
  }, []);

  if (!user) return null;
  const initial = (user.first_name || user.email).charAt(0).toUpperCase();
  const items = [
    { href: routes.dashboard, label: "Dashboard", icon: LayoutDashboard },
    { href: "/dashboard/seller/adverts", label: "My adverts", icon: Megaphone },
    ...(user.account_type === "business" ? [{ href: "/dashboard/business", label: "My business", icon: Store }] : []),
    { href: "/dashboard/buyer", label: "Buying", icon: User },
    { href: "/settings", label: "Account settings", icon: Settings },
  ];
  return (
    <div className="relative" ref={box}>
      <button suppressHydrationWarning
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-haspopup="menu"
        className="flex h-10 items-center gap-1.5 rounded-control pl-1 pr-2 hover:bg-navy-50"
      >
        <span className="grid size-8 place-items-center rounded-full bg-navy-800 text-sm font-bold text-white">{initial}</span>
        <ChevronDown className="size-4 text-muted" aria-hidden="true" />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 top-12 z-50 w-60 overflow-hidden rounded-card border border-line bg-white py-1 shadow-lift">
          <div className="border-b border-line px-4 py-3">
            <p className="truncate text-sm font-semibold">{user.full_name || user.first_name}</p>
            <p className="truncate text-xs text-muted">{user.email}</p>
          </div>
          {items.map(({ href, label, icon: Icon }) => (
            <Link key={href} href={href} role="menuitem" onClick={() => setOpen(false)} className="flex items-center gap-3 px-4 py-2.5 text-sm hover:bg-navy-50">
              <Icon className="size-4 text-muted" aria-hidden="true" />
              {label}
            </Link>
          ))}
          <button suppressHydrationWarning
            type="button"
            role="menuitem"
            onClick={() => {
              setOpen(false);
              void signOut();
            }}
            className="flex w-full items-center gap-3 border-t border-line px-4 py-2.5 text-left text-sm text-danger hover:bg-danger-soft"
          >
            <LogOut className="size-4" aria-hidden="true" />
            Sign out
          </button>
        </div>
      )}
    </div>
  );
}
