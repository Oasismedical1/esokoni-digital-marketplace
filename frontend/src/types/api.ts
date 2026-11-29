/** Shapes of the Django API answers used by the website. Keep in step with the serializers. */

import type { OrderingInfo } from "@/components/orders/types";

export type Paginated<T> = { count: number; next: string | null; previous: string | null; results: T[] };

export type AccountType = "individual" | "business" | "agent" | "dealer";

export type User = {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  account_type: AccountType;
  phone_number: string;
  phone_verified: boolean;
  email_verified: boolean;
  date_joined: string;
};

export type CategoryNode = {
  id: number;
  name: string;
  slug: string;
  icon: string;
  count: number;
  children: CategoryNode[];
};

export type ListingBadge = "featured" | "urgent" | "highlighted";

export type ListingCard = {
  public_reference: string;
  title: string;
  price: string | null;
  currency: string;
  negotiable: boolean;
  price_type: string;
  price_label: string;
  listing_type: string;
  listing_type_display: string;
  condition: string;
  category: { id: number; name: string; slug: string };
  location: string;
  photo: string | null;
  is_featured: boolean;
  seller_verified: boolean;
  published_at: string | null;
  views_count: number;
  badges: ListingBadge[];
};

export type ListingPhoto = { id: number; image: string; thumbnail: string | null; caption: string; is_primary: boolean };
export type ListingVideo = { id: number; provider: "upload" | "youtube" | "vimeo"; file: string | null; embed_url: string; caption: string };

export type ListingDetail = ListingCard & {
  description: string;
  quantity: number | null;
  condition_display: string;
  location_text: string;
  photos: ListingPhoto[];
  videos: ListingVideo[];
  specifications: { key: string; label: string; value: string; field_type: string }[];
  seller: { id: number; public_id: string; name: string; account_type: AccountType; phone_verified: boolean; member_since: string; rating?: { average: number; count: number } | null };
  business: { id: number; name: string; slug: string; verified: boolean; logo: string | null } | null;
  expires_at: string | null;
  advertiser_role: string;
  advertiser_role_display: string;
  disclaimer: string;
  /** Stage 8D: set when the seller takes online orders for this advert */
  ordering?: OrderingInfo | null;
  /** only when signed in */
  saved?: boolean;
};

export type Banner = {
  id: number;
  title: string;
  subtitle: string;
  image: string | null;
  mobile_image: string | null;
  link: string;
  button_label: string;
  placement: string;
};

export type HomeBusiness = {
  id: number;
  name: string;
  slug: string;
  business_type: string;
  district: string;
  spotlight: boolean;
  logo: string | null;
};

export type HomeData = {
  search_placeholder: string;
  search_examples: string[];
  categories: CategoryNode[];
  featured: ListingCard[];
  recent: ListingCard[];
  popular: ListingCard[];
  businesses_near_you: HomeBusiness[];
  recommended: ListingCard[];
  recently_viewed: ListingCard[];
  banners: { hero: Banner[]; middle: Banner[]; notice: Banner[] };
};

export type PlatformInfo = {
  [key: string]: unknown;
  policies?: Record<string, { version: string; title: string }>;
};

/** Django REST framework error bodies: {"detail": "..."} or {"field": ["message"]} */
export type ApiErrorBody = { detail?: string; code?: string; [field: string]: unknown };

export type Sponsor = {
  business: { id: number; name: string; slug: string; logo: string | null };
  category: string;
  until: string;
} | null;

export type SearchResponse = Paginated<ListingCard> & { search_words: string[]; sponsor: Sponsor };

/** One filter from /marketplace/categories/<slug>/filters/ (built from the category's details). */
export type DetailFilter = {
  key: string;
  label: string;
  type: "text" | "number" | "decimal" | "boolean" | "choice" | "date" | "multichoice" | "measurement" | "location";
  unit: string;
  help_text: string;
  param?: string;
  params?: [string, string];
  options?: { value: string; count?: number }[];
  options_from?: string;
};

export type CategoryFilters = {
  category: { id: number; name: string; slug: string };
  details: DetailFilter[];
  orderings: string[];
};
