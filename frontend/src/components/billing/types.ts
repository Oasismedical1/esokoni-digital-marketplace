export type Plan = {
  code: string;
  name: string;
  audience: string;
  subject: "personal" | "business" | "any";
  description: string;
  features: string[];
  price: string;
  currency: string;
  period_days: number;
  is_free: boolean;
  max_active_listings: number | null;
  max_photos_per_listing: number | null;
  max_staff: number | null;
  featured_credits: number;
  promotion_discount_percent: number;
};

export type PromotionType = {
  code: string;
  name: string;
  target: "listing" | "business";
  effect: string;
  description: string;
  price: string;
  duration_days: number;
  credits_granted: number;
  requires_verified_business: boolean;
  can_use_credit: boolean;
};

export type Invoice = {
  number: string;
  description: string;
  status: "unpaid" | "paid" | "cancelled" | "refunded" | string;
  status_display: string;
  currency: string;
  subtotal: string;
  discount: string;
  total: string;
  business: number | null;
  business_name: string | null;
  issued_at: string;
  due_at: string | null;
  paid_at: string | null;
  items: { kind: string; description: string; quantity: number; unit_price: string; amount: string }[];
  receipt: { number: string; amount: string; payment_method: string; issued_at: string } | null;
  latest_payment: { reference: string; status: string; method: string; created_at: string } | null;
};

export type PayMethod = { method: string; name: string; kind: "online" | "merchant_code"; covers?: string; merchant_code?: string; instant: boolean };

export type MyPackage = {
  account: { business: number | null; name: string };
  plan: Plan | null;
  subscription: { id: number; status: string; status_display: string; starts_at: string | null; ends_at: string | null } | null;
  on_free_plan: boolean;
  active_listings: number;
  listing_limit: number | null;
  listings_left: number | null;
  featured_credits: number;
  pending_invoice: string | null;
};

export const receiptUrl = (number: string) => `/api/backend/billing/receipts/${encodeURIComponent(number)}/print`;
