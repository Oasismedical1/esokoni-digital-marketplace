"""Finance monitoring and reconciliation (Stage 7.8). Read-only: nothing here can mark
a payment as successful. Successful payments only come from Stage 6 verification."""
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Sum
from django.utils import timezone

from . import platform
from .analytics import series


def _fee(provider, amount):
    pct = Decimal(str((platform.get("gateway_fee_percent", {}) or {}).get(provider, 0)))
    return (Decimal(amount or 0) * pct / Decimal(100)).quantize(Decimal("1"))


def overview(start, end, group="day"):
    from apps.billing.models import Invoice, PaymentAttempt, Promotion, Refund, Subscription
    now = timezone.now()
    paid = Invoice.objects.filter(status="paid", paid_at__gte=start, paid_at__lt=end)
    attempts = PaymentAttempt.objects.filter(created_at__gte=start, created_at__lt=end)
    done = PaymentAttempt.objects.filter(status="completed", completed_at__gte=start, completed_at__lt=end)
    gross = Decimal(paid.aggregate(s=Sum("total"))["s"] or 0)
    fees = sum((_fee(a.provider, a.paid_amount or a.amount) for a in done), Decimal(0))
    refunds = Decimal(Refund.objects.filter(created_at__gte=start, created_at__lt=end).aggregate(s=Sum("amount"))["s"] or 0)

    def by_district():
        out = {}
        for inv in paid.select_related("business__district", "user__esokoni_profile__location_district"):
            d = None
            if inv.business_id and inv.business.district_id:
                d = inv.business.district.name
            else:
                prof = getattr(inv.user, "esokoni_profile", None)
                d = prof.location_district.name if prof and prof.location_district_id else None
            key = d or "Unknown"
            out[key] = out.get(key, Decimal(0)) + inv.total
        return sorted(({"district": k, "revenue": v} for k, v in out.items()), key=lambda r: -r["revenue"])

    return {
        "period": {"from": start.date().isoformat(), "to": (end - timedelta(days=1)).date().isoformat()},
        "revenue": {"gross": gross, "estimated_gateway_fees": fees, "refunds": refunds,
                    "net_estimate": gross - fees - refunds,
                    "daily": series(paid, "paid_at", "day", Sum("total")),
                    "weekly": series(paid, "paid_at", "week", Sum("total")),
                    "monthly": series(paid, "paid_at", "month", Sum("total"))},
        "payments": {s: attempts.filter(status=s).count()
                     for s in ["completed", "pending", "submitted", "failed", "invalid", "reversed"]},
        "payments_by_method": list(done.values("provider").annotate(count=Count("id"), amount=Sum("paid_amount"))
                                   .order_by("-amount")),
        "subscriptions": {
            "active": Subscription.objects.filter(status="active", ends_at__gt=now).count(),
            "expiring_7_days": Subscription.objects.filter(status="active", ends_at__gt=now,
                                                           ends_at__lte=now + timedelta(days=7)).count(),
            "expired_in_period": Subscription.objects.filter(status="expired", ends_at__gte=start, ends_at__lt=end).count(),
        },
        "promotion_purchases": Promotion.objects.filter(starts_at__gte=start, starts_at__lt=end).count(),
        "revenue_by_package": list(Subscription.objects.filter(invoice_items__invoice__in=paid)
                                   .values("plan__name").annotate(revenue=Sum("invoice_items__amount"), count=Count("id"))
                                   .order_by("-revenue")),
        "revenue_by_district": by_district(),
        "note": "Gateway fees are estimates from the percentages in platform settings.",
    }


def reconciliation_rows(start, end):
    """One row per payment attempt in the period, with any problem spelled out."""
    from apps.billing.models import PaymentAttempt
    rows = []
    qs = (PaymentAttempt.objects.filter(created_at__gte=start, created_at__lt=end)
          .select_related("invoice", "invoice__receipt").order_by("created_at"))
    stale = timezone.now() - timedelta(hours=24)
    for a in qs:
        inv = a.invoice
        receipt = getattr(inv, "receipt", None)
        problems = []
        if a.status == "completed":
            if inv.status not in ("paid", "refunded", "reversed"):
                problems.append("completed payment but invoice not paid")
            if receipt is None:
                problems.append("no receipt")
            if a.paid_amount is not None and a.paid_amount < inv.total:
                problems.append("paid less than invoice")
        if a.status == "invalid":
            problems.append("needs review: provider details did not match")
        if a.status in ("pending", "initiated") and a.created_at < stale:
            problems.append("pending for over 24 hours")
        if a.status == "submitted" and a.created_at < stale:
            problems.append("merchant-code payment waiting over 24 hours")
        rows.append({
            "date": timezone.localtime(a.created_at).strftime("%Y-%m-%d %H:%M"), "reference": a.merchant_reference,
            "provider": a.provider, "provider_ref": a.order_tracking_id or a.confirmation_code or a.customer_reference,
            "invoice": inv.number, "invoice_status": inv.status, "invoice_total": inv.total,
            "attempt_status": a.status, "paid_amount": a.paid_amount, "receipt": receipt.number if receipt else "",
            "estimated_fee": _fee(a.provider, a.paid_amount) if a.status == "completed" else 0,
            "problems": "; ".join(problems),
        })
    return rows
