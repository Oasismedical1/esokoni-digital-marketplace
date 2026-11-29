"use client";

import { useQuery } from "@tanstack/react-query";

import { useSession } from "@/hooks/useSession";
import { api } from "@/services/api";
import type { ListingCard, Paginated } from "@/types/api";

export type DashboardSummary = {
  account: { name: string; account_type: string; phone_verified: boolean; email_verified: boolean; is_active: boolean; profile_missing: string[] };
  live_listings: number;
  expiring_soon: number;
  total_views: number;
  inquiries: { total: number; unanswered: number; sent_as_buyer: number };
  unread_notifications: number;
  favourites: number;
  saved_searches: number;
  businesses: { id: number; name: string; slug: string; status: string; my_role: string }[];
};

export type Favourite = { id: number; listing: ListingCard; available: boolean; created_at: string };
export type SavedSearch = {
  id: number;
  name: string;
  params: Record<string, string>;
  alerts_enabled: boolean;
  frequency: "instant" | "daily" | "weekly";
  channels: ("email" | "push")[];
  last_checked_at: string | null;
  created_at: string;
};

/** Lists from Django come either as pages ({results}) or plain arrays. */
export function rows<T>(data: Paginated<T> | T[] | undefined): T[] {
  if (!data) return [];
  return Array.isArray(data) ? data : data.results;
}

export function useSummary() {
  const { user } = useSession();
  return useQuery({
    queryKey: ["dashboard-summary", user?.id],
    enabled: Boolean(user),
    queryFn: () => api.get<DashboardSummary>("sellers/dashboard/"),
  });
}

export function useRecentlyViewed() {
  const { user } = useSession();
  return useQuery({
    queryKey: ["recently-viewed", user?.id],
    enabled: Boolean(user),
    queryFn: () => api.get<ListingCard[]>("buyers/recently-viewed/"),
  });
}
