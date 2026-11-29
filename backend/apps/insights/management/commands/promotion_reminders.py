"""Run once a day (next to billing_daily): tells advertisers 2 days before a paid promotion ends,
with its results so far, and a one-tap way to renew it."""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.insights.models import ListingDailyStat
from apps.insights.services import totals


class Command(BaseCommand):
    help = "Remind advertisers before a promotion ends, with its results."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=2, help="How many days before the end (default 2)")

    def handle(self, *args, **opts):
        from apps.billing.models import Promotion
        from apps.notifications.services import notify
        now = timezone.now()
        soon = now + timedelta(days=opts["days"])
        sent = 0
        for p in Promotion.objects.filter(status="active", ends_at__gt=now, ends_at__lte=soon).select_related("type", "listing", "business", "buyer"):
            if p.listing_id:
                t = totals(ListingDailyStat.objects.filter(listing=p.listing, day__gte=timezone.localdate(p.starts_at)))
                body = (f"So far: {t['views']} views and {t['contacts']} buyer contacts for '{p.listing.title}'. "
                        "Renew to stay at the top.")
                link = f"/billing/promote?listing={p.listing.public_reference}"
            else:
                body = "Renew to keep your business in front of buyers."
                link = f"/billing/promote?business={p.business_id}" if p.business_id else "/dashboard/billing"
            days_left = max(1, (p.ends_at - now).days + 1)
            n = notify(p.buyer, "promotion_ending", f"{p.type.name} ends in {days_left} day(s)", body, link,
                       dedupe_key=f"promotion-ending:{p.pk}:{timezone.localdate(p.ends_at)}")
            sent += 1 if n else 0
        self.stdout.write(self.style.SUCCESS(f"Promotion reminders sent: {sent}"))
