"""Which package a seller is on, and what it allows."""
from datetime import timedelta

from django.db.models import Sum
from django.utils import timezone

from ..models import CreditEntry, Plan, Subscription, subject_q


def free_plan():
    return Plan.objects.filter(is_free=True, is_active=True).order_by("sort_order").first()


def active_subscription(user, business=None):
    now = timezone.now()
    return (Subscription.objects.filter(subject_q(user, business), status="active", ends_at__gt=now)
            .select_related("plan").order_by("-ends_at").first())


def current_plan(user, business=None):
    """The paid plan in force, else the free plan, else None (no limits configured yet)."""
    sub = active_subscription(user, business)
    return sub.plan if sub else free_plan()


def listing_subject(listing):
    return listing.seller, listing.business


def limit_for(user, business, attr):
    plan = current_plan(user, business)
    return None if plan is None else getattr(plan, attr)


def active_listing_count(user, business, exclude_pk=None):
    from apps.listings.models import Listing
    qs = Listing.objects.filter(status__in=["published", "pending"])
    qs = qs.filter(business=business) if business is not None else qs.filter(seller=user, business__isnull=True)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    return qs.count()


def check_listing_limit(listing):
    """Returns None if allowed, else a message explaining the limit."""
    user, business = listing_subject(listing)
    limit = limit_for(user, business, "max_active_listings")
    if limit is None:
        return None
    used = active_listing_count(user, business, exclude_pk=listing.pk)
    if used < limit:
        return None
    plan = current_plan(user, business)
    who = f"{business.name} is" if business else "You are"
    return (f"{who} on the {plan.name} package, which allows {limit} active advert(s), and {used} are in use. "
            "Upgrade your package, or mark an advert as sold or archive it to free a space.")


def photo_limit(listing):
    user, business = listing_subject(listing)
    return limit_for(user, business, "max_photos_per_listing")


def staff_limit(business):
    return limit_for(business.owner, business, "max_staff")


def credit_balance(user, business=None):
    return CreditEntry.objects.filter(subject_q(user, business)).aggregate(s=Sum("change"))["s"] or 0


def grant_credits(user, business, amount, reason):
    if amount:
        CreditEntry.objects.create(user=user, business=business, change=amount, reason=reason)


def activate_subscription(sub, now=None):
    """Switch on a paid subscription. Renewing the same plan adds time after the
    current end date; choosing a different plan starts now and ends the old one."""
    now = now or timezone.now()
    current = active_subscription(sub.user, sub.business)
    if current and current.pk != sub.pk and current.plan_id == sub.plan_id:
        start = current.ends_at
    else:
        start = now
        if current and current.pk != sub.pk:
            current.status = "ended"
            current.ends_at = now
            current.note = f"Replaced by {sub.plan.name}"
            current.save(update_fields=["status", "ends_at", "note"])
    sub.starts_at = start
    sub.ends_at = start + timedelta(days=sub.plan.period_days)
    sub.status = "active"
    sub.reminder_days_sent = []
    sub.save()
    grant_credits(sub.user, sub.business, sub.plan.featured_credits, f"{sub.plan.name} package credits")
    if not sub.plan.is_free:
        from django.utils import timezone as tz
        from apps.notifications.services import notify
        who = f"{sub.business.name}: " if sub.business_id else ""
        until = f"until {tz.localtime(sub.ends_at):%d %b %Y}" if sub.ends_at else "with no end date"
        notify(sub.user, "subscription_activated", f"{who}{sub.plan.name} package active",
               f"Your package is active {until}.", "/billing/subscription",
               dedupe_key=f"sub-active:{sub.pk}:{sub.ends_at:%Y%m%d}" if sub.ends_at else f"sub-active:{sub.pk}")
    return sub
