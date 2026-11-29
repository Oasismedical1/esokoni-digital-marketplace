"""Monthly management KPIs from the ESOKONI 2027-2029 strategy."""
from datetime import date, datetime, time

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.utils import timezone

from .models import ListingDailyStat
from .services import totals


def month_bounds(year, month):
    start = date(year, month, 1)
    end = date(year + (month == 12), (month % 12) + 1, 1)
    tz = timezone.get_current_timezone()
    return start, end, timezone.make_aware(datetime.combine(start, time.min), tz), timezone.make_aware(datetime.combine(end, time.min), tz)


def _payers(paid):
    return {f"b{b}" if b else f"u{u}" for u, b in paid.values_list("user_id", "business_id")}


def _paid(dt_start, dt_end):
    from apps.billing.models import Invoice
    return Invoice.objects.filter(status="paid", paid_at__gte=dt_start, paid_at__lt=dt_end)


def month_kpis(year, month):
    from apps.billing.models import InvoiceItem
    from apps.inquiries.models import Inquiry
    from apps.listings.models import Listing
    from apps.reports.models import Report

    d_start, d_end, t_start, t_end = month_bounds(year, month)
    prev_y, prev_m = (year - 1, 12) if month == 1 else (year, month - 1)
    _, _, p_start, p_end = month_bounds(prev_y, prev_m)

    paid = _paid(t_start, t_end)
    revenue = paid.aggregate(s=Sum("total"))["s"] or 0
    payers = _payers(paid)
    prev_payers = _payers(_paid(p_start, p_end))
    renewed = payers & prev_payers
    by_kind = {k: float(InvoiceItem.objects.filter(invoice__in=paid, kind=k).aggregate(s=Sum("amount"))["s"] or 0)
               for k, _ in InvoiceItem.KINDS}
    stats = totals(ListingDailyStat.objects.filter(day__gte=d_start, day__lt=d_end))
    costs = float(getattr(settings, "ESOKONI_MONTHLY_COSTS", 8_400_000))
    reports = Report.objects.filter(created_at__gte=t_start, created_at__lt=t_end)

    history = []
    y, m = year, month
    for _ in range(6):
        _, _, hs, he = month_bounds(y, m)
        history.append({"month": f"{y}-{m:02d}", "revenue": float(_paid(hs, he).aggregate(s=Sum("total"))["s"] or 0)})
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)

    return {
        "month": f"{year}-{month:02d}",
        "currency": getattr(settings, "ESOKONI_CURRENCY", "UGX"),
        "listings": {
            "live_now": Listing.objects.live().count(),
            "new": Listing.objects.filter(created_at__gte=t_start, created_at__lt=t_end).count(),
        },
        "users": {"new": get_user_model().objects.filter(date_joined__gte=t_start, date_joined__lt=t_end).count()},
        "buyers": {
            "inquiries": Inquiry.objects.filter(created_at__gte=t_start, created_at__lt=t_end).count(),
            "contact_clicks": stats["contact_reveals"] + stats["whatsapp_clicks"] + stats["call_clicks"],
            "advert_views": stats["views"],
            "impressions": stats["impressions"],
        },
        "money": {
            "revenue": float(revenue),
            "invoices_paid": paid.count(),
            "by_kind": by_kind,
            "paying_advertisers": len(payers),
            "average_per_advertiser": round(float(revenue) / len(payers)) if payers else 0,
            "renewal_rate": round(100 * len(renewed) / len(prev_payers), 1) if prev_payers else None,
            "monthly_costs": costs,
            "break_even_progress": round(100 * float(revenue) / costs, 1) if costs else None,
            "result": float(revenue) - costs,
        },
        "quality": {
            "reports": reports.count(),
            "fraud_reports": reports.filter(reason__in=["scam", "fake", "stolen"]).count(),
        },
        "history": list(reversed(history)),
        "note": "Website visitor numbers come from the web analytics tool, not from this report.",
    }


def parse_month(value):
    today = timezone.localdate()
    try:
        y, m = [int(x) for x in str(value).split("-")[:2]]
        if 1 <= m <= 12 and 2020 <= y <= 2100:
            return y, m
    except (TypeError, ValueError):
        pass
    return today.year, today.month
