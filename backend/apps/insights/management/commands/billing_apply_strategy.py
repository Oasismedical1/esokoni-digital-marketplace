"""Applies the launch prices from the ESOKONI 2027-2029 business strategy to the packages and
promotions. Shows the changes first; nothing is saved without --apply. Safe to run again.

    python manage.py billing_apply_strategy            # see what would change
    python manage.py billing_apply_strategy --apply    # save it

Prices are a starting point: test them with real sellers, then adjust in the admin."""
from decimal import Decimal

from django.core.management.base import BaseCommand

from apps.billing.models import Plan, PromotionType

PROMOS = [
    dict(code="boost-30", name="Standard promoted advert - 30 days", target="listing", effect="search_boost", price=5000,
         duration_days=30, description="Your advert appears above ordinary adverts in search results for 30 days."),
    dict(code="featured-7", name="Featured advert - 7 days", target="listing", effect="featured", price=10000, duration_days=7,
         can_use_credit=True, description="Featured badge and top placement in its category for 7 days."),
    dict(code="featured-30", name="Featured advert - 30 days", target="listing", effect="featured", price=25000, duration_days=30,
         description="Featured badge and top placement in its category for 30 days."),
]
PLANS = [
    dict(code="business", name="Business", audience="business", subject="business", price=30000, period_days=30,
         max_active_listings=40, max_photos_per_listing=12, max_staff=2, featured_credits=2, promotion_discount_percent=10,
         features=["Business storefront page", "40 live adverts", "12 photos per advert", "2 staff accounts",
                   "2 featured credits a month", "10% off promotions", "Advert performance reports"]),
    dict(code="business-premium", name="Premium Business", audience="business", subject="business", price=75000, period_days=30,
         max_active_listings=150, max_photos_per_listing=15, max_staff=6, featured_credits=6, promotion_discount_percent=20,
         sort_order=25,
         features=["Everything in Business", "150 live adverts", "15 photos per advert", "6 staff accounts",
                   "6 featured credits a month", "20% off promotions", "Priority verification and support"]),
]


class Command(BaseCommand):
    help = "Apply the strategy's launch prices (shows changes; save with --apply)."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Save the changes")

    def _sync(self, model, rows, label, apply):
        for row in rows:
            row = dict(row)
            code = row.pop("code")
            obj = model.objects.filter(code=code).first()
            if obj is None:
                self.stdout.write(f"  NEW     {label} {code}: {row['name']} UGX {row['price']:,}")
                if apply:
                    model.objects.create(code=code, **{k: Decimal(v) if k == "price" else v for k, v in row.items()})
                continue
            changes = {k: v for k, v in row.items() if getattr(obj, k) != (Decimal(v) if k == "price" else v)}
            if not changes:
                self.stdout.write(f"  SAME    {label} {code}")
                continue
            if "price" in changes:
                self.stdout.write(f"  CHANGE  {label} {code}: UGX {obj.price:,.0f} -> UGX {row['price']:,}")
            else:
                self.stdout.write(f"  CHANGE  {label} {code}: {', '.join(changes)}")
            if apply:
                for k, v in changes.items():
                    setattr(obj, k, Decimal(v) if k == "price" else v)
                obj.save()

    def handle(self, *args, **opts):
        apply = opts["apply"]
        self._sync(PromotionType, PROMOS, "promotion", apply)
        self._sync(Plan, PLANS, "package", apply)
        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Saved.") if apply else self.style.WARNING("Nothing saved yet. Run again with --apply."))
        self.stdout.write("Homepage banners (from UGX 150,000/month) are sold with: admin > Advertising enquiries > custom invoice.")
