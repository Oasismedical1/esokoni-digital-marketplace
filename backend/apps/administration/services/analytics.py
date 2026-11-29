"""Marketplace analytics from live database records (Stage 7.9). Nothing is hard-coded."""
from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek
from django.utils import timezone

User = get_user_model()
TRUNC = {"day": TruncDay, "week": TruncWeek, "month": TruncMonth}


def period(params, default_days=30):
    """?from=YYYY-MM-DD&to=YYYY-MM-DD (or ?days=30). Returns aware datetimes [start, end)."""
    tz = timezone.get_current_timezone()
    today = timezone.localdate()
    try:
        end_d = datetime.strptime(params.get("to"), "%Y-%m-%d").date() if params.get("to") else today
    except ValueError:
        end_d = today
    try:
        if params.get("from"):
            start_d = datetime.strptime(params.get("from"), "%Y-%m-%d").date()
        else:
            start_d = end_d - timedelta(days=max(1, min(731, int(params.get("days", default_days)))) - 1)
    except ValueError:
        start_d = end_d - timedelta(days=default_days - 1)
    start = timezone.make_aware(datetime.combine(start_d, time.min), tz)
    end = timezone.make_aware(datetime.combine(end_d + timedelta(days=1), time.min), tz)
    return start, end


def series(qs, field, group, value=None):
    trunc = TRUNC.get(group, TruncDay)
    rows = qs.annotate(p=trunc(field)).values("p").annotate(n=value or Count("id")).order_by("p")
    return [{"period": r["p"].date().isoformat() if hasattr(r["p"], "date") else str(r["p"]), "value": r["n"] or 0}
            for r in rows]


def overview(start, end, group="day"):
    from apps.businesses.models import Business
    from apps.inquiries.models import Inquiry
    from apps.listings.models import Listing
    users = User.objects.filter(date_joined__gte=start, date_joined__lt=end)
    ads = Listing.objects.filter(created_at__gte=start, created_at__lt=end)
    enquiries = Inquiry.objects.filter(created_at__gte=start, created_at__lt=end)
    live = Listing.objects.live()
    return {
        "period": {"from": start.date().isoformat(), "to": (end - timedelta(days=1)).date().isoformat(), "group": group},
        "growth": {
            "new_users": users.count(),
            "new_users_series": series(users, "date_joined", group),
            "active_sellers": live.values("seller").distinct().count(),
            "active_businesses": live.filter(business__isnull=False).values("business").distinct().count(),
            "new_adverts": ads.count(),
            "new_adverts_series": series(ads, "created_at", group),
            "advert_views_on_new_adverts": ads.aggregate(v=Sum("views_count"))["v"] or 0,
            "enquiries": enquiries.count(),
            "enquiries_series": series(enquiries, "created_at", group),
        },
        "geography": {
            "users_by_district": list(User.objects.filter(esokoni_profile__location_district__isnull=False)
                                      .values(district=F("esokoni_profile__location_district__name"))
                                      .annotate(n=Count("id")).order_by("-n")[:30]),
            "live_adverts_by_district": list(live.exclude(district__isnull=True).values(district_name=F("district__name"))
                                             .annotate(n=Count("id")).order_by("-n")[:30]),
            "popular_towns": list(ads.exclude(town__isnull=True).values(town_name=F("town__name"))
                                  .annotate(n=Count("id")).order_by("-n")[:15]),
            "businesses_by_district": list(Business.objects.exclude(district__isnull=True)
                                           .values(district_name=F("district__name"))
                                           .annotate(n=Count("id")).order_by("-n")[:30]),
        },
        "categories": {
            "top_by_new_adverts": list(ads.values(category_name=F("category__name"))
                                       .annotate(n=Count("id")).order_by("-n")[:15]),
            "top_by_enquiries": list(enquiries.values(category_name=F("listing__category__name"))
                                     .annotate(n=Count("id")).order_by("-n")[:15]),
        },
        "commercial": commercial(start, end, group),
    }


def commercial(start, end, group="day"):
    from apps.billing.models import Invoice, Promotion, Subscription
    from apps.listings.models import Listing
    now = timezone.now()
    paid_subs = Subscription.objects.filter(status="active", ends_at__gt=now)
    paying_sellers = paid_subs.values("user").distinct().count()
    sellers = Listing.objects.live().values("seller").distinct().count()
    new_paid = Subscription.objects.filter(starts_at__gte=start, starts_at__lt=end, status__in=["active", "expired", "ended"])
    new_sellers = User.objects.filter(date_joined__gte=start, date_joined__lt=end,
                                      marketplace_listings__isnull=False).distinct().count()
    ended = Subscription.objects.filter(ends_at__gte=start, ends_at__lt=end, status__in=["expired", "active"])
    renewed = 0
    for s in ended.exclude(ends_at__gt=now)[:2000]:
        if Subscription.objects.filter(user=s.user, business=s.business, plan=s.plan, status__in=["active", "expired"],
                                       starts_at__gte=s.ends_at - timedelta(days=7),
                                       starts_at__lte=s.ends_at + timedelta(days=7)).exclude(pk=s.pk).exists():
            renewed += 1
    ended_count = ended.exclude(ends_at__gt=now).count()
    paid = Invoice.objects.filter(status="paid", paid_at__gte=start, paid_at__lt=end)
    return {
        "sellers_with_live_adverts": sellers,
        "paying_accounts": paying_sellers,
        "free_accounts_selling": max(0, sellers - paying_sellers),
        "new_paid_subscriptions": new_paid.count(),
        "conversion_rate_percent": round(100 * new_paid.count() / new_sellers, 1) if new_sellers else None,
        "promotions_bought": Promotion.objects.filter(starts_at__gte=start, starts_at__lt=end).count(),
        "renewal_rate_percent": round(100 * renewed / ended_count, 1) if ended_count else None,
        "revenue": paid.aggregate(s=Sum("total"))["s"] or 0,
        "revenue_series": series(paid, "paid_at", group, Sum("total")),
    }
