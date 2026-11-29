export type OrderStatus = "new" | "accepted" | "ready" | "delivered" | "completed" | "declined" | "cancelled";
export type OrderAction = "accept" | "decline" | "ready" | "delivered" | "complete" | "cancel" | "review";

/** What the advert page receives when the seller takes online orders (null otherwise). */
export type OrderingInfo = {
  pickup: boolean;
  delivery: boolean;
  delivery_fee: string | null;
  delivery_areas: string;
  max_quantity: number;
  in_stock: number;
  price_agreed_later: boolean;
};

export type OrderEvent = { kind: string; label: string; note: string; actor_name: string; created_at: string };

export type Order = {
  reference: string;
  status: OrderStatus;
  status_display: string;
  listing: { public_reference: string; title: string; status: string; photo: string | null } | null;
  title: string;
  unit_price: string | null;
  currency: string;
  quantity: number;
  fulfilment: "pickup" | "delivery";
  fulfilment_display: string;
  delivery_fee: string | null;
  subtotal: string | null;
  total: string | null;
  district: { id: number; name: string } | null;
  address: string;
  phone: string;
  note: string;
  decline_reason: string;
  cancel_reason: string;
  role: "buyer" | "seller";
  other_party: { name: string };
  conversation: number | null;
  actions: OrderAction[];
  created_at: string;
  accepted_at: string | null;
  ready_at: string | null;
  delivered_at: string | null;
  completed_at: string | null;
  closed_at: string | null;
  events?: OrderEvent[];
  review?: { rating: number; comment: string; created_at: string } | null;
};

/** The order card inside a chat message. */
export type ChatOrder = {
  reference: string;
  kind: string;
  status: OrderStatus;
  status_display: string;
  title: string;
  quantity: number;
  fulfilment: "pickup" | "delivery";
  currency: string;
  total: string | null;
};

export type OrderSettings = {
  accepts_orders: boolean;
  pickup: boolean;
  delivery: boolean;
  delivery_fee: string | null;
  delivery_areas: string;
  max_per_order: number;
  in_stock: number;
  orderable: boolean;
};

export type OrdersSummary = { buyer_open: number; seller_new: number; seller_open: number };
