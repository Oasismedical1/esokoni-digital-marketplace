"use client";

import { useQuery } from "@tanstack/react-query";

import { useSession } from "@/hooks/useSession";
import { api } from "@/services/api";

import type { OrdersSummary } from "./types";

/** Open orders for the dashboard tiles and menu. */
export function useOrdersSummary() {
  const { user } = useSession();
  return useQuery({
    queryKey: ["orders-summary", user?.id],
    enabled: Boolean(user),
    refetchInterval: 60_000,
    queryFn: () => api.get<OrdersSummary>("orders/summary/"),
  });
}
