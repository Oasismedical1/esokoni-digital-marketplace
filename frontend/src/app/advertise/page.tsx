import { BarChart3, Megaphone, Store, Users } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { AdvertiseForm } from "@/components/insights/AdvertiseForm";
import { Container } from "@/components/ui";

export const metadata: Metadata = {
  title: "Advertise with ESOKONI",
  description: "Homepage and category banners, business packages and promoted adverts for companies across Uganda. Monthly reports of impressions and clicks.",
  alternates: { canonical: "/advertise" },
};

const OFFERS = [
  { icon: Megaphone, title: "Homepage banners", text: "The first thing buyers see. From UGX 150,000 a month, with a monthly report of impressions and clicks." },
  { icon: BarChart3, title: "Category banners", text: "Reach buyers already looking in your category: vehicles, property, phones, agriculture and more." },
  { icon: Store, title: "Business packages", text: "A storefront page with your logo, staff accounts, more adverts and featured credits every month." },
  { icon: Users, title: "Promoted adverts", text: "Put individual products at the top of search results, with results you can see per advert." },
];

export default function AdvertisePage() {
  return (
    <Container className="py-8 pb-28 md:pb-12">
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_26rem]">
        <div>
          <h1 className="text-3xl font-extrabold text-navy-800 sm:text-4xl">Advertise with ESOKONI</h1>
          <p className="mt-3 max-w-2xl text-lg text-muted">Put your brand in front of people actively looking to buy across Uganda. Every paid placement comes with numbers: how many saw it, opened it and contacted you.</p>
          <ul className="mt-8 grid gap-4 sm:grid-cols-2">
            {OFFERS.map(({ icon: Icon, title, text }) => (
              <li key={title} className="rounded-card border border-line bg-white p-5 shadow-card">
                <Icon className="size-6 text-emerald-700" aria-hidden="true" />
                <h2 className="mt-3 font-bold text-navy-800">{title}</h2>
                <p className="mt-1 text-sm text-muted">{text}</p>
              </li>
            ))}
          </ul>
          <p className="mt-6 text-sm text-muted">
            Individual sellers: see <Link href="/pricing" className="font-semibold text-emerald-700 hover:underline">packages and promotions</Link> - you can buy them yourself online.
          </p>
        </div>
        <AdvertiseForm />
      </div>
    </Container>
  );
}
