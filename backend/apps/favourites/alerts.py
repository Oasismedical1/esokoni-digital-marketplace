from datetime import timedelta

from django.utils import timezone

from apps.listings.filters import apply_filters
from apps.listings.models import Listing
from apps.notifications.services import notify

from .models import SavedSearch

# how long after the last check a search with this frequency is due again
DUE_AFTER = {"instant": timedelta(0), "daily": timedelta(hours=23), "weekly": timedelta(days=6, hours=23)}


def _price(listing):
    if listing.price is None:
        return ""
    return f"UGX {listing.price:,.0f}"


def run_saved_search_alerts(now=None):
    """Notify users about ads published since their search was last checked.
    Daily and weekly searches get one grouped message (a digest) per period."""
    from apps.communications.models import NotificationDigest
    from apps.communications.services.template_service import absolute
    now = now or timezone.now()
    sent = 0
    for s in SavedSearch.objects.filter(alerts_enabled=True).select_related("user"):
        since = s.last_checked_at or s.created_at
        if now - since < DUE_AFTER.get(s.frequency, timedelta(0)):
            continue  # not due yet
        qs = apply_filters(Listing.objects.live().filter(published_at__gt=since, published_at__lte=now)
                           .exclude(seller=s.user), s.params)
        count = qs.count()
        if count:
            first = qs.first()
            items = [{"title": l.title, "reference": l.public_reference, "price": _price(l),
                      "url": absolute(f"/listings/{l.public_reference}")} for l in qs[:10]]
            when = {"daily": " today", "weekly": " this week"}.get(s.frequency, "")
            n = notify(s.user, "saved_search_match",
                       f"{count} new ad(s) for '{s.name}'{when}",
                       f"Latest: {first.title}" if first else "",
                       f"/saved-searches/{s.id}",
                       context={"items": items}, channels=s.channels or None,
                       dedupe_key=f"saved-search:{s.id}:{now:%Y%m%d%H%M}")
            NotificationDigest.objects.create(user=s.user, saved_search=s, frequency=s.frequency, period_start=since,
                                              period_end=now, items=items, item_count=count, notification=n)
            sent += 1
        s.last_checked_at = now
        s.save(update_fields=["last_checked_at"])
    return sent
