import { slugify } from "@/utils/format";

/**
 * Website addresses. Adverts keep their reference (ESK-ABC123) so links in e-mails, SMS and
 * shared posts never break, followed by a readable name for people and search engines:
 *   /listings/ESK-ABC123/toyota-premio-2015-soroti
 * These match the links the backend already sends in notifications and the sitemap.
 */
export const routes = {
  home: "/",
  search: (q?: Record<string, string>) => (q ? `/search?${new URLSearchParams(q)}` : "/search"),
  category: (slug: string) => `/categories/${slug}`,
  listing: (ref: string, title?: string) => `/listings/${ref}${title ? `/${slugify(title)}` : ""}`,
  business: (slug: string) => `/businesses/${slug}`,
  seller: (publicId: string) => `/sellers/${publicId}`,
  page: (slug: string) => `/pages/${slug}`,
  login: (next?: string) => (next ? `/auth/login?next=${encodeURIComponent(next)}` : "/auth/login"),
  register: "/auth/register",
  postAd: "/post-advertisement",
  messages: "/messages",
  notifications: "/notifications",
  favourites: "/dashboard/buyer/favourites",
  dashboard: "/dashboard",
};
