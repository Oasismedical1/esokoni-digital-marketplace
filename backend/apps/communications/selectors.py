"""Read-only queries used by the views."""
from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from apps.notifications.models import Notification

from . import catalog
from .models import NotificationDelivery


def notifications_for(user, params):
    qs = Notification.objects.filter(user=user)
    archived = str(params.get("archived", "")).lower()
    if archived in ("1", "true", "yes"):
        qs = qs.filter(is_archived=True)
    elif archived != "all":
        qs = qs.filter(is_archived=False)
    if str(params.get("unread", "")).lower() in ("1", "true", "yes"):
        qs = qs.filter(is_read=False)
    cats = [c.strip() for c in str(params.get("category", "")).split(",") if c.strip()]
    if cats:
        expanded = set()
        for c in cats:
            expanded.update(catalog.MENU_FILTERS.get(c, [c]))
        kinds = catalog.kinds_in(expanded)
        qs = qs.filter(kind__in=kinds) if "general" not in expanded else qs.filter(
            Q(kind__in=kinds) | ~Q(kind__in=list(catalog.KIND_CATEGORY)))
    q = str(params.get("q", "")).strip()
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(body__icontains=q))
    return qs.order_by("-created_at", "-id")


def unread_counts(user):
    rows = (Notification.objects.filter(user=user, is_read=False, is_archived=False)
            .values("kind").annotate(n=Count("id")))
    by_cat = {}
    total = 0
    for r in rows:
        cat = catalog.category_of(r["kind"])
        by_cat[cat] = by_cat.get(cat, 0) + r["n"]
        total += r["n"]
    menu = {name: sum(by_cat.get(c, 0) for c in cats) for name, cats in catalog.MENU_FILTERS.items()}
    return {"unread": total, "by_category": by_cat, "menu": menu}


def provider_stats(channel, hours=24):
    since = timezone.now() - timedelta(hours=hours)
    qs = NotificationDelivery.objects.filter(channel=channel, created_at__gte=since)
    counts = dict(qs.values_list("status").annotate(n=Count("id")))
    last_ok = (NotificationDelivery.objects.filter(channel=channel, status__in=("sent", "delivered", "read"))
               .order_by("-sent_at").values_list("sent_at", flat=True).first())
    backlog = NotificationDelivery.objects.filter(channel=channel, status__in=("pending", "retrying", "sending")).count()
    return {"last_24h": counts, "last_success_at": last_ok, "waiting": backlog}
