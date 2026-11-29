"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/services/api";

export type District = { id: number; name: string; slug: string; region: number | null };

export function useDistricts() {
  return useQuery({
    queryKey: ["districts"],
    queryFn: () => api.get<District[]>("locations/districts/"),
    staleTime: 60 * 60 * 1000,
  });
}
