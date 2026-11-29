"""Counting and reading advert performance."""
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import F, Sum
from django.utils import timezone

from .models import METRICS, BannerDailyStat, ListingDailyStat


def today():
    return timezone.localdate()


def bump(listing_id, metric, n=1, day=None):
    """Add n to one counter for an advert today. Never raises: statistics must not break the site."""
    if metric not in METRICS or not listing_id or n <= 0:
        return
    day = day or today()
    try:
        updated = ListingDailyStat.objects.filter(listing_id=listing_id, day=day).update(**{metric: F(metric) + n})
        if not updated:
            try:
                with transaction.atomic():
                    ListingDailyStat.objects.create(listing_id=listing_id, day=day, **{metric: n})
            except IntegrityError:  # created by a parallel request a moment ago
                ListingDailyStat.objects.filter(listing_id=listing_id, day=day).update(**{metric: F(metric) + n})
    except Exception:
        pass


def bump_many(listing_ids, metric):
    """Impressions arrive in batches from the results pages."""
    counts = {}
    for i in listing_ids:
        counts[i] = counts.get(i, 0) + 1
    for i, n in counts.items():
        bump(i, metric, n)


def bump_banner(banner_id, metric, n=1):
    if metric not in ("impressions", "clicks") or not banner_id:
        return
    day = today()
    try:
        if not BannerDailyStat.objects.filter(banner_id=banner_id, day=day).update(**{metric: F(metric) + n}):
            try:
                with transaction.atomic():
                    BannerDailyStat.objects.create(banner_id=banner_id, day=day, **{metric: n})
            except IntegrityError:
                BannerDailyStat.objects.filter(banner_id=banner_id, day=day).update(**{metric: F(metric) + n})
    except Exception:
        pass


def totals(qs):
    agg = qs.aggregate(**{m: Sum(m) for m in METRICS})
    out = {m: agg[m] or 0 for m in METRICS}
    out["contacts"] = out["contact_reveals"] + out["whatsapp_clicks"] + out["call_clicks"] + out["inquiries"]
    out["click_rate"] = round(100 * out["views"] / out["impressions"], 1) if out["impressions"] else None
    return out


def listing_report(listing, days=30):
    """Daily numbers for one advert, plus how each promotion did against the same number of days before it."""
    end = today()
    start = end - timedelta(days=days - 1)
    rows = {r.day: r for r in ListingDailyStat.objects.filter(listing=listing, day__gte=start, day__lte=end)}
    series = []
    d = start
    while d <= end:
        r = rows.get(d)
        series.append({"day": d.isoformat(), **{m: (getattr(r, m) if r else 0) for m in METRICS}})
        d += timedelta(days=1)
    promotions = []
    try:
        from apps.billing.models import Promotion
        for p in Promotion.objects.filter(listing=listing, starts_at__isnull=False).select_related("type").order_by("-starts_at")[:10]:
            p_start = timezone.localdate(p.starts_at)
            p_end = min(timezone.localdate(p.ends_at) if p.ends_at else end, end)
            length = max(1, (p_end - p_start).days + 1)
            during = totals(ListingDailyStat.objects.filter(listing=listing, day__gte=p_start, day__lte=p_end))
            before = totals(ListingDailyStat.objects.filter(listing=listing, day__gte=p_start - timedelta(days=length),
                                                            day__lt=p_start))
            promotions.append({"id": p.id, "name": p.type.name, "status": p.status, "starts": p_start.isoformat(),
                               "ends": (timezone.localdate(p.ends_at).isoformat() if p.ends_at else None),
                               "days": length, "during": during, "before": before})
    except Exception:
        pass
    return {
        "reference": listing.public_reference,
        "title": listing.title,
        "status": listing.status,
        "expires_at": listing.expires_at,
        "days": days,
        "totals": totals(ListingDailyStat.objects.filter(listing=listing, day__gte=start, day__lte=end)),
        "all_time": totals(ListingDailyStat.objects.filter(listing=listing)),
        "series": series,
        "promotions": promotions,
    }
