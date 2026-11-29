import type { BadgeTone } from "@/components/ui";

import type { OrderStatus } from "./types";

export const ORDER_TONE: Record<OrderStatus, BadgeTone> = {
  new: "gold",
  accepted: "emerald",
  ready: "emerald",
  delivered: "navy",
  completed: "emerald",
  declined: "danger",
  cancelled: "neutral",
};

/** Short words for each step, as the buyer and the seller see them. */
export function statusText(status: OrderStatus, role: "buyer" | "seller", fulfilment: "pickup" | "delivery") {
  const pickup = fulfilment === "pickup";
  switch (status) {
    case "new":
      return role === "seller" ? "New - accept or decline" : "Waiting for the seller";
    case "accepted":
      return "Accepted";
    case "ready":
      return pickup ? "Ready for pickup" : "On the way";
    case "delivered":
      return role === "buyer" ? "Handed over - confirm you received it" : "Handed over";
    case "completed":
      return "Received";
    case "declined":
      return "Declined";
    default:
      return "Cancelled";
  }
}

export const CHAT_LINE: Record<string, string> = {
  placed: "New order",
  accepted: "Order accepted",
  declined: "Order declined",
  ready: "Order ready",
  delivered: "Order handed over",
  completed: "Order received",
  cancelled: "Order cancelled",
  expired: "Order closed",
};
