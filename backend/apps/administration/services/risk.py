"""Risk monitoring (Stage 7.7). Rules raise ALERTS for staff; they never punish anyone.
Run `python manage.py risk_scan` hourly or daily; some checks also run on events."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.utils import timezone

from apps.notifications.services import notify

from ..models import AccountEvent, ListingFlag, RiskAlert, RiskAssessment
from . import platform

User = get_user_model()
WEIGHTS = {"low": 1, "medium": 3, "high": 6}


def raise_alert(kind, level, detail, user=None, listing=None, business=None, evidence=None):
    """One open alert per kind and subject; repeated findings update the evidence."""
    existing = RiskAlert.objects.filter(kind=kind, user=user, listing=listing, business=business,
                                        status__in=["open", "reviewing"]).first()
    if existing:
        if WEIGHTS[level] > WEIGHTS[existing.level]:
            existing.level = level
        existing.detail = detail[:255]
        existing.evidence = evidence or existing.evidence
        existing.save(update_fields=["level", "detail", "evidence"])
        return existing, False
    alert = RiskAlert.objects.create(kind=kind, level=level, detail=detail[:255], user=user, listing=listing,
                                     business=business, evidence=evidence or {})
    if level == "high":
        from ..permissions import has_admin_perm
        for staff in User.objects.filter(is_staff=True, is_active=True)[:50]:
            if has_admin_perm(staff, "risk.view"):
                notify(staff, "staff_alert", "High risk alert", detail[:200], f"/admin/risk-alerts/{alert.id}")
    if user is not None:
        reassess(user)
    return alert, True


def reassess(user):
    alerts = RiskAlert.objects.filter(user=user, status__in=["open", "reviewing"])
    score = sum(WEIGHTS.get(a.level, 1) for a in alerts)
    level = "high" if score >= 6 else "medium" if score >= 3 else "low"
    RiskAssessment.objects.update_or_create(user=user, defaults={
        "score": score, "level": level, "factors": [f"{a.kind}: {a.detail}" for a in alerts[:20]]})
    return level


# ---------------- event checks ----------------

def on_login(user, email, ok, ip, user_agent=""):
    from apps.communications.services.account_events import device_hash, new_device_alert
    device = device_hash(user_agent)
    event = AccountEvent.objects.create(user=user, email_tried=(email or "")[:254], ip_address=ip, device=device,
                                        kind="login_ok" if ok else "login_failed")
    if user is None:
        return
    if ok:  # security alert for a sign-in from a browser/app not seen in 180 days (never on the first sign-in)
        earlier = AccountEvent.objects.filter(user=user, kind="login_ok").exclude(pk=event.pk)
        # rows from before Stage 8 have no fingerprint: treat them as "known" so nobody gets a false alarm
        if earlier.exists() and not earlier.filter(Q(device=device) | Q(device=""),
                                                   created_at__gte=timezone.now() - timedelta(days=180)).exists():
            new_device_alert(user, user_agent, ip)
    hour = timezone.now() - timedelta(hours=1)
    limit = int(platform.get("risk_failed_login_limit", 5))
    failed = AccountEvent.objects.filter(Q(user=user) | Q(email_tried__iexact=user.email), kind="login_failed",
                                         created_at__gte=hour).count()
    if not ok and failed >= limit:
        raise_alert("failed_logins", "medium", f"{failed} failed sign-ins in the last hour", user=user,
                    evidence={"failed_last_hour": failed})
    if ok:
        day = timezone.now() - timedelta(hours=24)
        ips = set(AccountEvent.objects.filter(user=user, kind="login_ok", created_at__gte=day)
                  .exclude(ip_address__isnull=True).values_list("ip_address", flat=True))
        if len(ips) >= 5:
            raise_alert("many_locations", "low", f"Signed in from {len(ips)} different addresses in 24 hours",
                        user=user, evidence={"ips": sorted(ips)[:10]})


def on_contact_change(user, what, ip=None):
    AccountEvent.objects.create(user=user, kind="contact_changed", detail=what[:255], ip_address=ip)
    week = timezone.now() - timedelta(days=7)
    n = AccountEvent.objects.filter(user=user, kind="contact_changed", created_at__gte=week).count()
    if n >= 3:
        raise_alert("contact_changes", "medium", f"Contact details changed {n} times in 7 days", user=user)


# ---------------- periodic scan ----------------

def scan(now=None):
    """Look across recent activity and raise alerts. Returns how many new alerts."""
    from apps.listings.models import Listing
    from apps.reports.models import Report
    now = now or timezone.now()
    new = 0
    month = now - timedelta(days=30)

    # many adverts in a short time (flags from automated checks)
    for row in (ListingFlag.objects.filter(kind="burst", created_at__gte=month).values("listing__seller")
                .annotate(n=Count("id"))):
        u = User.objects.filter(pk=row["listing__seller"]).first()
        if u:
            _, c = raise_alert("posting_burst", "medium", "Posted many adverts within an hour", user=u)
            new += c

    # identical photos used by different sellers
    for row in (ListingFlag.objects.filter(kind="duplicate_photo", is_resolved=False).values("listing__seller")
                .annotate(n=Count("id"))):
        u = User.objects.filter(pk=row["listing__seller"]).first()
        if u:
            level = "high" if row["n"] >= 3 else "medium"
            _, c = raise_alert("reused_photos", level, f"{row['n']} advert photo(s) also used by other sellers", user=u)
            new += c

    # prohibited-word attempts
    for row in (ListingFlag.objects.filter(kind="prohibited_term", created_at__gte=month).values("listing__seller")
                .annotate(n=Count("id")).filter(n__gte=2)):
        u = User.objects.filter(pk=row["listing__seller"]).first()
        if u:
            _, c = raise_alert("prohibited_attempts", "medium", f"{row['n']} adverts with watched/blocked words in 30 days", user=u)
            new += c

    # the same phone number on several accounts
    for row in (User.objects.exclude(phone_number="").filter(is_active=True).values("phone_number")
                .annotate(n=Count("id")).filter(n__gte=3)):
        for u in User.objects.filter(phone_number=row["phone_number"], is_active=True):
            _, c = raise_alert("shared_phone", "medium", f"Phone number shared by {row['n']} accounts", user=u,
                               evidence={"phone": row["phone_number"]})
            new += c

    # frequent rejections
    for row in (Listing.objects.filter(status="rejected", reviewed_at__gte=month).values("seller")
                .annotate(n=Count("id")).filter(n__gte=3)):
        u = User.objects.filter(pk=row["seller"]).first()
        if u:
            _, c = raise_alert("frequent_rejections", "high" if row["n"] >= 5 else "medium",
                               f"{row['n']} adverts rejected in 30 days", user=u)
            new += c

    # repeated reports against one seller
    for row in (Report.objects.filter(created_at__gte=month, reported_user__isnull=False).values("reported_user")
                .annotate(n=Count("reporter", distinct=True)).filter(n__gte=3)):
        u = User.objects.filter(pk=row["reported_user"]).first()
        if u:
            _, c = raise_alert("repeated_reports", "high", f"Reported by {row['n']} different people in 30 days", user=u)
            new += c
    return new
