import { ShoppingBag } from "lucide-react";
import Link from "next/link";

import { Badge } from "@/components/ui";
import { formatMoney } from "@/utils/format";

import { CHAT_LINE, ORDER_TONE, statusText } from "./status";
import type { ChatOrder } from "./types";

/** An order step inside a chat: what happened, the order now, and a button to open it. */
export function OrderChatCard({ order, body, mine, role, time }: { order: ChatOrder; body: string; mine: boolean; role: "buyer" | "seller"; time: string }) {
  const extra = body.split("\n").slice(1).filter((l) => !l.startsWith(`${order.quantity} x`) && !l.startsWith("Total:"));
  return (
    <div className={`w-full max-w-[85%] rounded-2xl border bg-white p-3 text-sm shadow-card sm:max-w-sm ${mine ? "rounded-br-sm border-emerald-200" : "rounded-bl-sm border-gold-200"}`}>
      <p className="flex items-center gap-2 font-bold text-navy-800">
        <span className="grid size-7 place-items-center rounded-full bg-emerald-700 text-white">
          <ShoppingBag className="size-4" aria-hidden="true" />
        </span>
        {CHAT_LINE[order.kind] || "Order"} · {order.reference}
      </p>
      <p className="mt-2 font-semibold text-ink">
        {order.quantity} x {order.title}
      </p>
      <p className="text-muted">
        {order.fulfilment === "delivery" ? "Delivery" : "Pickup"} · {order.total === null ? "price to be agreed" : formatMoney(order.total, order.currency)}
      </p>
      {extra.length > 0 && <p className="mt-1 whitespace-pre-line break-words text-ink">{extra.join("\n")}</p>}
      <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
        <Badge tone={ORDER_TONE[order.status]}>Now: {statusText(order.status, role, order.fulfilment)}</Badge>
        <Link href={`/dashboard/orders/${order.reference}`} className="text-sm font-semibold text-emerald-700 hover:underline">
          {role === "seller" && order.status === "new" ? "Accept or decline" : "Open order"}
        </Link>
      </div>
      <p className="mt-1 text-right text-[10px] text-muted">{time}</p>
    </div>
  );
}
