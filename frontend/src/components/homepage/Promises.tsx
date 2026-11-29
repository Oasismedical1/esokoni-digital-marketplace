import { BadgeCheck, MapPin, MessageCircle, ShieldCheck, Smartphone, Store } from "lucide-react";
import Link from "next/link";

import { buttonClasses } from "@/components/ui";
import { routes } from "@/lib/routes";

const WHY = [
  { icon: ShieldCheck, title: "Every advert checked", text: "Our team reviews adverts before they go live and acts quickly on reports." },
  { icon: BadgeCheck, title: "Verified sellers", text: "Look for the green badge: identity or business checked by ESOKONI." },
  { icon: MapPin, title: "Near you", text: "Find what is for sale in your district, from Soroti to Kampala and beyond." },
  { icon: Store, title: "Business storefronts", text: "Shops, dealers and agents get their own page with all their adverts." },
];

export function WhyEsokoni() {
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      {WHY.map(({ icon: Icon, title, text }) => (
        <div key={title} className="rounded-card border border-line bg-white p-5 shadow-card">
          <span className="grid size-11 place-items-center rounded-full bg-emerald-50 text-emerald-700">
            <Icon className="size-5" aria-hidden="true" />
          </span>
          <p className="mt-3 font-bold text-navy-800">{title}</p>
          <p className="mt-1 text-sm text-muted">{text}</p>
        </div>
      ))}
    </div>
  );
}

const STEPS = [
  { n: 1, title: "Create a free account", text: "Sign up with your e-mail and phone number. One account for buying and selling." },
  { n: 2, title: "Post or find an advert", text: "Add clear photos and a fair price, or search by category and district." },
  { n: 3, title: "Connect and close the deal", text: "Chat in ESOKONI messages, call or WhatsApp. Meet safely and pay when satisfied." },
];

export function HowItWorks() {
  return (
    <div className="rounded-card bg-white p-6 shadow-card sm:p-8">
      <ol className="grid gap-6 md:grid-cols-3">
        {STEPS.map((s) => (
          <li key={s.n} className="flex gap-4">
            <span className="grid size-10 shrink-0 place-items-center rounded-full bg-navy-800 text-lg font-extrabold text-gold-300">{s.n}</span>
            <span>
              <span className="block font-bold text-navy-800">{s.title}</span>
              <span className="mt-1 block text-sm text-muted">{s.text}</span>
            </span>
          </li>
        ))}
      </ol>
      <div className="mt-6 flex flex-wrap gap-3 border-t border-line pt-6">
        <Link href={routes.register} className={buttonClasses("primary", "md")}>
          Create a free account
        </Link>
        <Link href="/pages/safety-tips" className={buttonClasses("outline", "md")}>
          <MessageCircle className="size-4" aria-hidden="true" />
          Read the safety tips
        </Link>
      </div>
    </div>
  );
}

/** Shown only when NEXT_PUBLIC_APP_URL is set (Stage 10 mobile app). */
export function AppPromo() {
  const url = process.env.NEXT_PUBLIC_APP_URL;
  if (!url) return null;
  return (
    <div className="flex flex-col items-start gap-4 rounded-card bg-navy-800 p-6 text-white sm:flex-row sm:items-center sm:p-8">
      <Smartphone className="size-10 text-gold-300" aria-hidden="true" />
      <div className="flex-1">
        <p className="text-xl font-extrabold">ESOKONI on your phone</p>
        <p className="text-navy-100">Get alerts for new adverts and reply to buyers faster.</p>
      </div>
      <a href={url} className={buttonClasses("gold", "lg")}>
        Get the app
      </a>
    </div>
  );
}
