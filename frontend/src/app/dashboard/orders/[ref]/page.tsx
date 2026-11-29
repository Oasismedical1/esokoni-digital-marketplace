"use client";

import { useParams } from "next/navigation";

import { OrderDetail } from "@/components/orders/OrderDetail";

export default function OrderPage() {
  const { ref } = useParams<{ ref: string }>();
  return <OrderDetail reference={ref} />;
}
