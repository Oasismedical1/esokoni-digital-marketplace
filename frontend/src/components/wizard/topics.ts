/**
 * ESOKONI Wizard content. A guided help card with fixed answers written by the ESOKONI team -
 * it is not an AI and does not pretend to be one. Edit the wording here.
 */
export type Topic = { id: string; title: string; steps: string[]; link?: { label: string; href: string } };
export type Audience = "visitor" | "seller" | "business";

export const AUDIENCES: { id: Audience; label: string }[] = [
  { id: "visitor", label: "New here" },
  { id: "seller", label: "Selling" },
  { id: "business", label: "Business" },
];

export const TOPICS: Record<Audience, Topic[]> = {
  visitor: [
    {
      id: "register",
      title: "How do I register?",
      steps: [
        "Tap Register at the top of the page.",
        "Choose Individual, Business, Dealer or Agent. Every account can buy and sell.",
        "Enter your name, e-mail, phone number and a password.",
        "Type the 6-digit code we send to confirm your e-mail. Verifying your phone adds a badge to your adverts.",
      ],
      link: { label: "Create a free account", href: "/auth/register" },
    },
    {
      id: "search",
      title: "How do I search?",
      steps: [
        "Type what you want in the search box, for example 'Toyota Premio' or 'land in Soroti'.",
        "Pick a category and a district to narrow the results.",
        "Use the filters for price, condition and details such as make or plot size.",
        "Save the search to get an alert when new matching adverts are posted.",
      ],
      link: { label: "Browse categories", href: "/categories" },
    },
    {
      id: "contact",
      title: "How do I contact a seller?",
      steps: [
        "Open the advert and use the 'Contact the seller' box to send a message.",
        "Sign in to see the seller's phone number and WhatsApp, if they allow it.",
        "Replies arrive in your ESOKONI messages and notifications.",
      ],
    },
    {
      id: "safety",
      title: "How do I stay safe?",
      steps: [
        "Meet in a busy public place and inspect the item before paying.",
        "Never send money in advance or share your PIN or codes.",
        "For land and houses, check the title at the land registry first.",
        "Report any advert that looks wrong. Our team reviews every report.",
      ],
      link: { label: "Read the safety tips", href: "/pages/safety-tips" },
    },
    {
      id: "advertise",
      title: "How do I advertise?",
      steps: [
        "Sign in or register, then tap Post advert.",
        "Choose the category, add clear photos, a title, price and location.",
        "Submit. Most adverts go live after a quick check.",
      ],
      link: { label: "Post an advert", href: "/post-advertisement" },
    },
  ],
  seller: [
    {
      id: "create",
      title: "Create an advertisement",
      steps: [
        "Tap Post advert.",
        "Pick the most specific category, for example Vehicles, then Cars.",
        "Fill in the details buyers search for: make, year, size, condition.",
        "Set a fair price and say if it is negotiable.",
        "Submit. You will be told when it goes live.",
      ],
      link: { label: "Post an advert", href: "/post-advertisement" },
    },
    {
      id: "photos",
      title: "Take good photographs",
      steps: [
        "Use daylight and a clean background.",
        "Show the whole item first, then close-ups and any faults.",
        "Hold the phone steady. Blurry photos get fewer enquiries.",
        "Up to 10 photos; the first one is the cover photo.",
      ],
    },
    {
      id: "category",
      title: "Choose the right category",
      steps: [
        "Buyers filter by category, so the right one brings more enquiries.",
        "Choose the deepest level that fits, for example Phones then Smartphones.",
        "Not sure? Search for a similar advert and see where it is listed.",
      ],
      link: { label: "See all categories", href: "/categories" },
    },
    {
      id: "manage",
      title: "Manage my adverts",
      steps: [
        "Open your dashboard and go to My adverts.",
        "Edit, pause, mark as sold or renew an advert from there.",
        "Answer enquiries quickly. Fast replies sell faster.",
      ],
      link: { label: "Go to my adverts", href: "/dashboard/seller/adverts" },
    },
    {
      id: "plans",
      title: "Choose a subscription",
      steps: [
        "Free adverts are always available within the free limits.",
        "Plans add more adverts, featured placement and longer durations.",
        "Pay by mobile money or card through Pesapal. The plan starts once payment is confirmed.",
      ],
      link: { label: "See the plans", href: "/pricing" },
    },
  ],
  business: [
    {
      id: "storefront",
      title: "Create a storefront",
      steps: [
        "Open your dashboard and choose My business.",
        "Add the business name, logo, location, opening hours and contacts.",
        "Your storefront gets its own page that lists all your adverts.",
      ],
      link: { label: "Set up my business", href: "/dashboard/business" },
    },
    {
      id: "team",
      title: "Invite team members",
      steps: [
        "In My business, open Team.",
        "Invite staff by e-mail and choose what they may do.",
        "Each person signs in with their own account. No shared passwords.",
      ],
    },
    {
      id: "verify",
      title: "Submit verification documents",
      steps: [
        "In My business, open Verification.",
        "Upload your registration certificate or trading licence.",
        "Once approved, your business shows a verified badge.",
      ],
    },
    {
      id: "promote",
      title: "Promote my business",
      steps: [
        "Feature your best adverts so they appear at the top of results.",
        "Spotlight places your business on the homepage.",
        "Share your storefront link on WhatsApp and Facebook.",
      ],
      link: { label: "See promotion options", href: "/pricing" },
    },
  ],
};

/** Topics to show first on a given page. */
export function suggestedFor(path: string): string[] {
  if (path.startsWith("/listings/")) return ["contact", "safety"];
  if (path.startsWith("/search") || path.startsWith("/categories")) return ["search"];
  if (path.startsWith("/post-advertisement")) return ["create", "photos", "category"];
  if (path.startsWith("/auth/register")) return ["register"];
  if (path.startsWith("/dashboard/business")) return ["storefront", "verify"];
  return [];
}
