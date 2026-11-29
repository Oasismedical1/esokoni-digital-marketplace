import { Mail } from "lucide-react";
import Link from "next/link";
import { Suspense } from "react";

import { Logo } from "@/components/brand/Logo";
import { routes } from "@/lib/routes";
import { serverFetch } from "@/lib/server-api";
import type { CategoryNode } from "@/types/api";

import { Year } from "./Year";

type PageLink = { slug: string; title: string; show_in_footer: boolean };

const linkCls = "text-navy-200 hover:text-white";

async function FooterCategories() {
  const cats = await serverFetch<CategoryNode[]>("/marketplace/categories/", { revalidate: 600 }).catch(() => [] as CategoryNode[]);
  return (
    <>
      {cats.slice(0, 8).map((c) => (
        <li key={c.id}>
          <Link href={routes.category(c.slug)} className={linkCls}>
            {c.name}
          </Link>
        </li>
      ))}
      <li>
        <Link href="/categories" className="font-semibold text-emerald-300 hover:text-white">
          All categories
        </Link>
      </li>
    </>
  );
}

async function FooterPages() {
  const pages = await serverFetch<PageLink[]>("/pages/", { revalidate: 600 }).catch(() => [] as PageLink[]);
  return (
    <>
      {pages
        .filter((p) => p.show_in_footer)
        .map((p) => (
          <li key={p.slug}>
            <Link href={routes.page(p.slug)} className={linkCls}>
              {p.title}
            </Link>
          </li>
        ))}
    </>
  );
}

function Column({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="text-sm font-semibold uppercase tracking-wider text-white">{title}</p>
      <ul className="mt-3 space-y-2 text-sm">{children}</ul>
    </div>
  );
}

const loading = <li className="text-navy-300">Loading...</li>;

export function SiteFooter() {
  // Lucide no longer ships brand logos, so social links are short text labels (set the addresses in .env.local)
  const social = [
    { href: process.env.NEXT_PUBLIC_FACEBOOK_URL, label: "Facebook", short: "f" },
    { href: process.env.NEXT_PUBLIC_INSTAGRAM_URL, label: "Instagram", short: "IG" },
    { href: process.env.NEXT_PUBLIC_WHATSAPP_URL, label: "WhatsApp", short: "WA" },
  ].filter((s) => s.href);
  return (
    <footer className="mt-16 bg-navy-800 pb-20 text-navy-100 md:pb-0">
      <div className="mx-auto grid max-w-7xl gap-8 px-4 py-12 sm:px-6 md:grid-cols-2 lg:grid-cols-5 lg:px-8">
        <div className="space-y-4 lg:col-span-1">
          <Logo inverted tagline />
          <p className="max-w-xs text-sm text-navy-200">Building connections. Creating opportunities.</p>
          <div className="flex gap-2">
            {social.map(({ href, label, short }) => (
              <a key={label} href={href} aria-label={label} className="grid size-9 place-items-center rounded-full bg-white/10 text-xs font-bold hover:bg-white/20" rel="noopener noreferrer" target="_blank">
                {short}
              </a>
            ))}
            <a href="mailto:support@esokoni.com" aria-label="E-mail" className="grid size-9 place-items-center rounded-full bg-white/10 hover:bg-white/20">
              <Mail className="size-4" />
            </a>
          </div>
        </div>
        <Column title="Marketplace">
          <Suspense fallback={loading}>
            <FooterCategories />
          </Suspense>
        </Column>
        <Column title="Sell on ESOKONI">
          <li><Link href={routes.postAd} className={linkCls}>Post an advert</Link></li>
          <li><Link href="/pricing" className={linkCls}>Seller packages</Link></li>
          <li><Link href="/businesses" className={linkCls}>Find a business</Link></li>
          <li><Link href="/advertise" className={linkCls}>Advertise with us</Link></li>
          <li><Link href="/dashboard/business" className={linkCls}>Business storefronts</Link></li>
          <li><Link href={routes.dashboard} className={linkCls}>My dashboard</Link></li>
        </Column>
        <Column title="ESOKONI">
          <Suspense fallback={loading}>
            <FooterPages />
          </Suspense>
        </Column>
        <Column title="Policies">
          <li><Link href="/policies/terms" className={linkCls}>Terms of use</Link></li>
          <li><Link href="/policies/privacy" className={linkCls}>Privacy policy</Link></li>
          <li><Link href="/pages/safety-tips" className={linkCls}>Stay safe</Link></li>
          <li><Link href="/pages/contact" className={linkCls}>Report a problem</Link></li>
        </Column>
      </div>
      <div className="border-t border-navy-700 py-5 text-center text-xs text-navy-300">
        © <Year /> ESOKONI · Teso Digital Technologies · Soroti, Uganda
      </div>
    </footer>
  );
}
