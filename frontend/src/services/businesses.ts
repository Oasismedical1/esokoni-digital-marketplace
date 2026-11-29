import { api } from "./api";

/** Business storefronts and management (details filled in Stage 9.8). */
export const businessesService = {
  list: (params?: Record<string, string>) => api.get<unknown>("businesses/", params),
  detail: (slug: string) => api.get<unknown>(`businesses/${slug}/`),
};
