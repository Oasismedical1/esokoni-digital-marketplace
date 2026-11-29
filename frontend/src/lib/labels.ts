/** Words shown for the codes the API uses. */
export const CONDITION_LABELS: Record<string, string> = {
  new: "New",
  like_new: "Like new",
  used_good: "Used - good",
  used_fair: "Used - fair",
  refurbished: "Refurbished",
};

export const LISTING_TYPE_LABELS: Record<string, string> = {
  sale: "For sale",
  rent: "For rent",
  lease: "For lease",
  hire: "For hire",
  service: "Services",
  opportunity: "Business opportunity",
};

export const POSTED_LABELS: Record<string, string> = { today: "Today", "7d": "Last 7 days", "30d": "Last 30 days" };

export const SELLER_TYPE_LABELS: Record<string, string> = {
  individual: "Individual",
  business: "Business",
  dealer: "Dealer",
  agent: "Agent",
};

export const ORDERING_LABELS: Record<string, string> = {
  relevant: "Most relevant",
  newest: "Newest first",
  oldest: "Oldest first",
  price_asc: "Price: low to high",
  price_desc: "Price: high to low",
  popular: "Most viewed",
};
