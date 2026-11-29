"""Creates the starting packages and promotions ONCE (it never overwrites anything
you have changed in admin). Prices are illustrative launch prices from the
blueprint - check them against the market and edit them in admin."""
from decimal import Decimal

from django.core.management.base import BaseCommand

from apps.billing.models import Plan, PromotionType

PLANS = [
    dict(code="free", name="Free", audience="free", subject="any", is_free=True, price=0, sort_order=0,
         max_active_listings=2, max_photos_per_listing=5, max_staff=0, featured_credits=0,
         description="Start selling at no cost.",
         features=["2 active adverts", "5 photos per advert", "Buyer enquiries and messages", "Buy promotions any time"]),
    dict(code="individual", name="Individual", audience="individual", subject="personal", price=10000, sort_order=10,
         max_active_listings=10, max_photos_per_listing=8, max_staff=0, featured_credits=1,
         features=["10 active adverts", "8 photos per advert", "1 featured credit a month"]),
    dict(code="business", name="Business", audience="business", subject="business", price=40000, sort_order=20,
         max_active_listings=40, max_photos_per_listing=12, max_staff=2, featured_credits=3, promotion_discount_percent=10,
         features=["40 active adverts", "12 photos per advert", "2 staff accounts", "3 featured credits a month", "10% off promotions"]),
    dict(code="dealer", name="Dealer", audience="dealer", subject="any", price=100000, sort_order=30,
         max_active_listings=150, max_photos_per_listing=15, max_staff=5, featured_credits=10, promotion_discount_percent=15,
         features=["150 active adverts", "15 photos per advert", "5 staff accounts", "10 featured credits a month", "15% off promotions"]),
    dict(code="agent", name="Agent", audience="agent", subject="any", price=100000, sort_order=40,
         max_active_listings=150, max_photos_per_listing=15, max_staff=5, featured_credits=10, promotion_discount_percent=15,
         features=["150 active adverts", "15 photos per advert", "5 staff accounts", "10 featured credits a month", "15% off promotions"]),
    dict(code="enterprise", name="Enterprise", audience="enterprise", subject="business", price=0, sort_order=50,
         is_public=False, max_active_listings=None, max_photos_per_listing=20, max_staff=None, featured_credits=30,
         promotion_discount_percent=25, description="Custom pricing, set up by ESOKONI staff.",
         features=["Unlimited adverts", "Unlimited staff", "Custom pricing"]),
]

PROMOS = [
    dict(code="featured-7", name="Featured advert - 7 days", target="listing", effect="featured", price=5000, duration_days=7, can_use_credit=True, sort_order=1),
    dict(code="featured-14", name="Featured advert - 14 days", target="listing", effect="featured", price=8000, duration_days=14, sort_order=2),
    dict(code="featured-30", name="Featured advert - 30 days", target="listing", effect="featured", price=15000, duration_days=30, sort_order=3),
    dict(code="boost-7", name="Search boost - 7 days", target="listing", effect="search_boost", price=4000, duration_days=7, sort_order=4),
    dict(code="highlight-7", name="Category highlight - 7 days", target="listing", effect="category_highlight", price=3000, duration_days=7, sort_order=5),
    dict(code="urgent-7", name="Urgent-sale badge - 7 days", target="listing", effect="urgent", price=2000, duration_days=7, sort_order=6),
    dict(code="homepage-7", name="Homepage placement - 7 days", target="listing", effect="homepage", price=20000, duration_days=7, max_active=8, sort_order=7),
    dict(code="spotlight-7", name="Business spotlight - 7 days", target="business", effect="business_spotlight", price=20000, duration_days=7, requires_verified_business=True, sort_order=10),
    dict(code="storefront-30", name="Storefront promotion - 30 days", target="business", effect="storefront", price=30000, duration_days=30, requires_verified_business=True, sort_order=11),
    dict(code="sponsor-7", name="Category sponsorship - 7 days", target="business", effect="category_sponsor", price=50000, duration_days=7, max_active=1, requires_verified_business=True, sort_order=12),
    dict(code="ad-pack-10", name="Advert package - 10 featured credits", target="business", effect="ad_package", price=40000, duration_days=90, credits_granted=10, sort_order=13),
    dict(code="homepage-business-7", name="Homepage business placement - 7 days", target="business", effect="homepage_business", price=25000, duration_days=7, max_active=8, requires_verified_business=True, sort_order=14),
]


class Command(BaseCommand):
    help = "Create the starting packages and promotions (only those that don't exist yet)."

    def handle(self, *args, **options):
        made = 0
        for row in PLANS:
            row = dict(row)
            row["price"] = Decimal(row["price"])
            _, created = Plan.objects.get_or_create(code=row.pop("code"), defaults=row)
            made += created
        for row in PROMOS:
            row = dict(row)
            row["price"] = Decimal(row["price"])
            row.setdefault("description", "Illustrative launch price - review in admin.")
            _, created = PromotionType.objects.get_or_create(code=row.pop("code"), defaults=row)
            made += created
        self.stdout.write(self.style.SUCCESS(f"Created {made} new item(s). Edit prices and limits in Django admin > Billing."))
