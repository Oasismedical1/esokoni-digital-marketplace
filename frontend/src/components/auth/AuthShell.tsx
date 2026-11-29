import { BadgeCheck, MessageCircle, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";

import { Logo } from "@/components/brand/Logo";

/** The frame for sign-in, registration and code pages: form on the right, reassurance on the left. */
export function AuthShell({ title, subtitle, children, wide = false }: { title: string; subtitle?: ReactNode; children: ReactNode; wide?: boolean }) {
  return (
    <div className="bg-surface px-4 py-8 sm:py-12">
      <div className={`mx-auto grid overflow-hidden rounded-card bg-white shadow-lift lg:grid-cols-[1fr_1.15fr] ${wide ? "max-w-5xl" : "max-w-4xl"}`}>
        <aside className="hidden flex-col justify-between bg-navy-800 p-8 text-white lg:flex">
          <div>
            <Logo inverted />
            <p className="mt-8 text-2xl font-extrabold leading-snug">
              Building connections.
              <br />
              <span className="text-emerald-400">Creating opportunities.</span>
            </p>
          </div>
          <ul className="space-y-4 text-sm text-white/85">
            <li className="flex gap-3">
              <BadgeCheck className="size-5 shrink-0 text-gold-400" aria-hidden="true" />
              One account to buy and to sell. Become a seller any time.
            </li>
            <li className="flex gap-3">
              <MessageCircle className="size-5 shrink-0 text-gold-400" aria-hidden="true" />
              Talk to buyers and sellers in ESOKONI messages.
            </li>
            <li className="flex gap-3">
              <ShieldCheck className="size-5 shrink-0 text-gold-400" aria-hidden="true" />
              Your phone number stays hidden until you choose to share it.
            </li>
          </ul>
        </aside>
        <section className="p-6 sm:p-10">
          <h1 className="text-2xl font-extrabold text-navy-800 sm:text-3xl">{title}</h1>
          {subtitle && <p className="mt-2 text-muted">{subtitle}</p>}
          <div className="mt-6">{children}</div>
        </section>
      </div>
    </div>
  );
}
