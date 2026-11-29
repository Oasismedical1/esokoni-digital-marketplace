"""Creates notifications and decides which channels each one goes to (8.1, 8.12).

Other modules never import a provider. They call apps.notifications.services.notify(),
which lands here. Everything is written inside the caller's database transaction
(outbox pattern); sending starts only after that transaction commits.
"""
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.notifications.models import Notification

from .. import catalog
from ..models import EXTERNAL_CHANNELS, NotificationDelivery, NotificationEvent
from ..providers.base import get_provider
from . import consent_service, delivery_service
from .preferences import enabled_channels


def create(user, kind, title, body="", link="", *, context=None, dedupe_key=None, channels=None):
    """In-app notification + one delivery per allowed external channel.
    Returns the Notification, or None when it was a duplicate or not wanted."""
    if user is None:
        return None
    category = catalog.category_of(kind)
    wanted = enabled_channels(user, category)
    if "in_app" not in wanted:
        return None  # only possible for optional categories such as marketing
    if dedupe_key and NotificationEvent.objects.filter(key=dedupe_key[:190]).exists():
        return None
    payload = {"title": title[:200], "body": body, "link": link[:255], "kind": kind}
    payload.update(_plain(context or {}))
    try:
        with transaction.atomic():  # savepoint: a duplicate key never spoils the caller's transaction
            n = Notification.objects.create(user=user, kind=kind, title=title[:200], body=body, link=link[:255])
            event = NotificationEvent.objects.create(key=dedupe_key[:190] if dedupe_key else None, event_type=kind,
                                                     user=user, notification=n, payload=payload)
    except IntegrityError:
        return None
    targets = [c for c in EXTERNAL_CHANNELS if c in wanted and (channels is None or c in channels
                                                                  or catalog.default_for(category, c)[2])]
    _make_deliveries(event, n, user, targets, category)
    return n


def send_direct(user, event_type, channel, context, to=None):
    """A message that is not a notification-centre item (codes, password reset).
    Always essential; still recorded and tracked like every other delivery."""
    payload = _plain(context)
    if to:
        payload["to"] = str(to)
    event = NotificationEvent.objects.create(event_type=event_type, user=user, payload=payload)
    made = _make_deliveries(event, None, user, [channel], "account_security", direct=True)
    return made[0] if made else None


def _make_deliveries(event, notification, user, targets, category, direct=False):
    made = []
    providers = {}
    for ch in targets:
        if ch not in providers:
            providers[ch] = get_provider(ch)
        p = providers[ch]
        if p is None:
            continue  # channel switched off
        if not direct and not channel_ready(user, ch, category):
            continue
        made.append(NotificationDelivery.objects.create(event=event, notification=notification, user=user, channel=ch,
                                                        provider=p.name, next_attempt_at=timezone.now()))
    delivery_service.schedule([d.pk for d in made])
    return made


def channel_ready(user, channel, category):
    """Can this channel reach this person right now, legally and technically?"""
    if not user.is_active and category != "account_security":
        return False
    purpose = "marketing" if category == "marketing" else "service"
    if purpose == "marketing" and not consent_service.has_consent(user, channel, "marketing"):
        return False
    if channel == "email":
        email = getattr(user, "email", "") or ""
        return bool(email) and not email.startswith("deleted-") and not delivery_service.email_suppressed(user)
    if channel == "sms":
        return bool(user.phone_number) and bool(getattr(user, "phone_verified", False))
    if channel == "whatsapp":
        return bool(user.phone_number) and consent_service.has_consent(user, "whatsapp", purpose)
    if channel == "push":
        return user.device_tokens.filter(is_active=True).exists()
    return False


def _plain(ctx):
    """Keep only JSON-friendly values in the outbox."""
    out = {}
    for k, v in ctx.items():
        if isinstance(v, (str, int, float, bool)) or v is None:
            out[k] = v
        elif isinstance(v, (list, tuple)):
            out[k] = [x if isinstance(x, (str, int, float, bool, dict)) else str(x) for x in v][:50]
        elif isinstance(v, dict):
            out[k] = {str(a): str(b) for a, b in v.items()}
        else:
            out[k] = str(v)
    return out
