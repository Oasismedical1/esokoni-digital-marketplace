export type Totals = {
  impressions: number;
  views: number;
  contact_reveals: number;
  whatsapp_clicks: number;
  call_clicks: number;
  shares: number;
  saves: number;
  inquiries: number;
  contacts: number;
  click_rate: number | null;
};
export type Day = Omit<Totals, "contacts" | "click_rate"> & { day: string };
export type PromotionResult = { id: number; name: string; status: string; starts: string; ends: string | null; days: number; during: Totals; before: Totals };
export type ListingReport = {
  reference: string;
  title: string;
  status: string;
  expires_at: string | null;
  days: number;
  totals: Totals;
  all_time: Totals;
  series: Day[];
  promotions: PromotionResult[];
};
export type Summary = {
  days: number;
  totals: Totals;
  adverts: { reference: string; title: string; status: string; impressions: number; views: number; contacts: number; saves: number }[];
};
