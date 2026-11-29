import type { ListingDetail, ListingPhoto } from "@/types/api";

export type ListingStatus = "draft" | "pending" | "published" | "rejected" | "expired" | "sold" | "suspended" | "archived";

/** What the seller sees about their own advert (Django: OwnerListingSerializer). */
export type OwnerListing = Omit<ListingDetail, "photos"> & {
  photos: ListingPhoto[];
  district: number | null;
  town: number | null;
  locality: number | null;
  status: ListingStatus;
  status_display: string;
  review_notes: string;
  submitted_at: string | null;
  sold_at: string | null;
  attributes: Record<string, string>;
  authorisation_note: string;
  inquiries_count: number;
  created_at: string;
  updated_at: string;
  videos: (ListingDetail["videos"][number] & { status?: string; rejection_reason?: string })[];
};

export type FieldSchema = {
  id: number;
  key: string;
  label: string;
  field_type: "text" | "number" | "decimal" | "boolean" | "choice" | "date" | "multichoice" | "measurement" | "location";
  is_required: boolean;
  options: string[];
  unit: string;
  help_text: string;
  min_value: string | null;
  max_value: string | null;
  max_length: number | null;
};

export type CategorySchema = {
  id: number;
  name: string;
  slug: string;
  breadcrumb: { id: number; name: string; slug: string }[];
  children: { id: number; name: string; slug: string }[];
  fields_schema: FieldSchema[];
  allowed_listing_types: string[];
  is_prohibited: boolean;
};

export const STATUS_TONE: Record<ListingStatus, "navy" | "emerald" | "gold" | "neutral" | "danger" | "warning"> = {
  draft: "neutral",
  pending: "gold",
  published: "emerald",
  rejected: "danger",
  expired: "warning",
  sold: "navy",
  suspended: "danger",
  archived: "neutral",
};

export const LISTING_TYPES: [string, string][] = [
  ["sale", "For sale"],
  ["rent", "For rent"],
  ["lease", "For lease"],
  ["hire", "For hire"],
  ["service", "Service offered"],
  ["opportunity", "Business opportunity"],
];

export const CONDITIONS: [string, string][] = [
  ["new", "New"],
  ["like_new", "Like new"],
  ["used_good", "Used - good"],
  ["used_fair", "Used - fair"],
  ["refurbished", "Refurbished"],
  ["not_applicable", "Does not apply (land, services ...)"],
];

export const PRICE_TYPES: [string, string][] = [
  ["negotiable", "Negotiable price"],
  ["fixed", "Fixed price"],
  ["on_request", "Price on request"],
  ["contact", "Contact me for the price"],
  ["free", "Free"],
];

export const ADVERTISER_ROLES: [string, string][] = [
  ["owner", "I own it"],
  ["agent", "I am an agent for the owner"],
  ["dealer", "Dealer / reseller"],
  ["business", "Business stock"],
];
