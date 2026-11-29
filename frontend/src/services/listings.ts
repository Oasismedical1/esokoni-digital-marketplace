import type { CategoryNode, HomeData, ListingCard, ListingDetail, Paginated } from "@/types/api";

import { api } from "./api";

export type SearchParams = Record<string, string | undefined>;

export const listingsService = {
  home: () => api.get<HomeData>("marketplace/home/"),
  categories: () => api.get<CategoryNode[]>("marketplace/categories/"),
  categoryFilters: (slug: string) => api.get<Record<string, unknown>>(`marketplace/categories/${slug}/filters/`),
  search: (params: SearchParams) => api.get<Paginated<ListingCard>>("marketplace/search/", params),
  detail: (ref: string) => api.get<ListingDetail>(`listings/${ref}/`),
  toggleFavourite: (ref: string) => api.post<{ saved: boolean }>(`listings/${ref}/favourite/`),
  inquire: (ref: string, message: string) => api.post(`listings/${ref}/inquire/`, { message }),
};
