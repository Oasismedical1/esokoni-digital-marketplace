"use client";

import Link from "next/link";

import { PageTitle } from "@/components/dashboard/DashboardShell";
import { OrdersList } from "@/components/orders/OrdersList";

export default function OrdersReceivedPage() {
  return (
    <>
      <PageTitle title="Orders received" text="Accept or decline new orders quickly. The buyer pays you on pickup or delivery." />
      <OrdersList
        role="seller"
        empty={
          <>
            <p className="text-muted">No orders yet. Switch on online orders for an advert to let buyers order straight away.</p>
            <Link href="/dashboard/seller/adverts" className="font-semibold text-emerald-700 hover:underline">Go to My adverts</Link>
          </>
        }
      />
    </>
  );
}
