"use client";

import Link from "next/link";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { OrdersList } from "@/components/orders/OrdersList";
import { routes } from "@/lib/routes";

export default function MyOrdersPage() {
  return (
    <>
      <PageTitle title="My orders" text="Orders you placed online. Confirm when you receive them, then rate the seller." />
      <OrdersList
        role="buyer"
        empty={
          <>
            <p className="text-muted">You have not ordered anything yet. Look for adverts with Order now.</p>
            <Link href={routes.search()} className="font-semibold text-emerald-700 hover:underline">Browse adverts</Link>
          </>
        }
      />
    </>
  );
}
