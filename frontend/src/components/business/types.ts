export type BusinessStatus = "draft" | "pending" | "under_review" | "needs_documents" | "verified" | "rejected" | "suspended";

export type Business = {
  id: number;
  name: string;
  slug: string;
  is_spotlight: boolean;
  is_promoted: boolean;
  business_type: string;
  business_type_display: string;
  description: string;
  category: number | null;
  phone: string;
  whatsapp: string;
  whatsapp_url: string | null;
  email: string;
  website: string;
  facebook: string;
  instagram: string;
  tiktok: string;
  district: number | null;
  town: number | null;
  locality: number | null;
  physical_address: string;
  logo: string | null;
  banner: string | null;
  status: BusinessStatus;
  verified: boolean;
  verification_note: string;
  is_active: boolean;
  created_at: string;
  listings_count: number;
  active_categories: { id: number; name: string; slug: string }[];
  // insiders only
  registration_number?: string;
  rejection_reason?: string;
  verified_at?: string | null;
  owner?: number;
  my_role?: string;
};

export const BUSINESS_TYPES: [string, string][] = [
  ["company", "Registered company"],
  ["sole", "Sole proprietorship"],
  ["partnership", "Partnership"],
  ["retail", "Retail shop"],
  ["wholesale", "Wholesale business"],
  ["dealer", "Motor vehicle dealership"],
  ["agency", "Property agency"],
  ["agri", "Agricultural dealer"],
  ["service", "Service provider"],
  ["other", "Other business"],
];

export const BUSINESS_STATUS: Record<BusinessStatus, { label: string; tone: "navy" | "emerald" | "gold" | "neutral" | "danger" | "warning" }> = {
  draft: { label: "Not yet submitted", tone: "neutral" },
  pending: { label: "Waiting for verification", tone: "gold" },
  under_review: { label: "Being checked", tone: "gold" },
  needs_documents: { label: "More documents needed", tone: "warning" },
  verified: { label: "Verified", tone: "emerald" },
  rejected: { label: "Not approved", tone: "danger" },
  suspended: { label: "Suspended", tone: "danger" },
};

export const ROLES: [string, string][] = [
  ["admin", "Business admin - everything except ownership"],
  ["manager", "Manager - adverts, enquiries, shop details"],
  ["listing_manager", "Listing manager - adverts only"],
  ["viewer", "Viewer - can look, not change"],
];
