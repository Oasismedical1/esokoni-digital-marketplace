"""Sending, retrying and tracking deliveries (8.14).

Rules:
* a delivery is claimed with one conditional UPDATE, so two workers can never send it twice;
* temporary failures are retried with exponential backoff (1, 2, 4, 8 ... minutes, max 1 hour);
* "sent" only means the provider accepted the message. "delivered"/"read" come only from
  provider callbacks;
* codes and addresses are wiped from the outbox once nothing is left to send.
"""
import importlib.util
import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .. import catalog
from ..models import MessageLog, NotificationDelivery
from ..providers.base import Message, get_provider

log = logging.getLogger("esokoni.communications")

STALE_SENDING = timedelta(minutes=10)
MAX_BACKOFF = 3600

# provider words -> our status
CALLBACK_STATUS = {
    "success": "delivered", "delivered": "delivered", "read": "read", "opened": "read",
    "sent": "sent", "submitted": "sent", "buffered": "sent", "accepted": "sent", "queued": "sent",
    "failed": "failed", "rejected": "failed", "undelivered": "failed", "bounced": "failed", "hard_bounce": "failed",
    "soft_bounce": "failed", "complaint": "failed", "spam": "failed", "blocked": "failed", "invalid": "failed",
}
RANK = {"pending": 0, "retrying": 0, "sending": 1, "sent": 2, "delivered": 3, "read": 4, "failed": 5, "cancelled": 5}


def delivery_mode():
    mode = getattr(settings, "COMMS_DELIVERY_MODE", "auto")
    if mode != "auto":
        return mode
    if getattr(settings, "CELERY_BROKER_URL", "") and importlib.util.find_spec("celery"):
        return "celery"
    return "inline" if settings.DEBUG else "queue"


def schedule(ids):
    """Start sending after the surrounding transaction commits (nothing is lost if it rolls back)."""
    if not ids:
        return
    mode = delivery_mode()
    if mode == "queue":
        return  # the process_outbox job (every minute) picks them up

    def kick():
        if mode == "celery":
            from ..tasks import deliver_delivery
            for pk in ids:
                deliver_delivery.delay(pk)
        else:
            for pk in ids:
                try:
                    deliver(pk)
                except Exception:  # never break the user's request because a provider is down
                    log.exception("Inline delivery %s failed", pk)
    transaction.on_commit(kick)


def _claim(pk, now):
    return NotificationDelivery.objects.filter(
        pk=pk, status__in=("pending", "retrying"), next_attempt_at__lte=now
    ).update(status="sending", locked_at=now, attempts=F("attempts") + 1) == 1


def deliver(pk):
    now = timezone.now()
    if not _claim(pk, now):
        return None  # already taken, finished, or not due yet
    d = NotificationDelivery.objects.select_related("event", "user", "notification").get(pk=pk)
    provider = get_provider(d.channel)
    if provider is None:
        return _finish(d, "cancelled", error="Channel switched off")
    from . import builders
    message, masked, problem = builders.build(d)
    if problem:
        return _finish(d, "cancelled", error=problem)
    d.destination = masked
    d.provider = provider.name
    message.reference = f"D{d.pk}"
    try:
        result = provider.send(message)
    except Exception as exc:  # a provider bug must not leave the row stuck in "sending"
        log.exception("Provider %s crashed", provider.name)
        from ..providers.base import Result
        result = Result(ok=False, temporary=True, error=f"{type(exc).__name__}: {exc}"[:200])
    MessageLog.objects.create(delivery=d, channel=d.channel, provider=provider.name, direction="out", ok=result.ok,
                              status=str(result.status or "")[:40], http_status=result.http_status,
                              provider_message_id=(result.message_id or "")[:190],
                              summary={**(result.summary or {}), **({"error": result.error} if result.error else {})})
    if result.invalid_tokens:
        from ..models import DeviceToken
        DeviceToken.objects.filter(token__in=result.invalid_tokens).update(
            is_active=False, deactivated_at=timezone.now(), deactivated_reason="rejected by push service")
    if result.ok:
        d.provider_message_id = (result.message_id or "")[:190]
        d.sent_at = timezone.now()
        return _finish(d, "sent")
    if result.temporary and d.attempts < d.max_attempts:
        delay = min(MAX_BACKOFF, 60 * 2 ** (d.attempts - 1))
        d.next_attempt_at = timezone.now() + timedelta(seconds=delay)
        d.last_error = result.error[:255]
        d.status = "retrying"
        d.save()
        if delivery_mode() == "celery":
            from ..tasks import deliver_delivery
            deliver_delivery.apply_async((d.pk,), countdown=delay)
        return d
    return _finish(d, "failed", error=result.error or "Provider refused the message")


def _finish(d, status, error=""):
    d.status = status
    if error:
        d.last_error = error[:255]
    d.locked_at = None
    d.save()
    _scrub(d.event)
    return d


def _scrub(event):
    """Wipe codes and addresses from the outbox once every delivery of the event is finished."""
    if event.deliveries.exclude(status__in=NotificationDelivery.FINAL).exists():
        return
    if any(k in event.payload for k in catalog.SENSITIVE_KEYS):
        event.payload = {k: ("***" if k in catalog.SENSITIVE_KEYS else v) for k, v in event.payload.items()}
        event.save(update_fields=["payload"])


def process_due(limit=500):
    """Safety net and queue-mode worker: send what is due, rescue rows stuck in "sending"."""
    now = timezone.now()
    stuck = NotificationDelivery.objects.filter(status="sending", locked_at__lt=now - STALE_SENDING)
    rescued = stuck.update(status="retrying", next_attempt_at=now, locked_at=None,
                           last_error="Worker stopped while sending; retried")
    ids = list(NotificationDelivery.objects.filter(status__in=("pending", "retrying"), next_attempt_at__lte=now)
               .order_by("next_attempt_at").values_list("pk", flat=True)[:limit])
    results = {"rescued": rescued, "sent": 0, "failed": 0, "retrying": 0, "cancelled": 0}
    for pk in ids:
        d = deliver(pk)
        if d is not None:
            results[d.status] = results.get(d.status, 0) + 1
    return results


def apply_callback(channel, provider, message_id, provider_status, error="", raw=None):
    """Status report from a provider webhook. Never moves a delivery backwards."""
    status = CALLBACK_STATUS.get(str(provider_status or "").strip().lower().replace(" ", "_"))
    d = NotificationDelivery.objects.filter(channel=channel, provider_message_id=str(message_id)[:190]).first()
    MessageLog.objects.create(delivery=d, channel=channel, provider=provider, direction="callback",
                              ok=status in ("sent", "delivered", "read"), status=str(provider_status)[:40],
                              provider_message_id=str(message_id)[:190],
                              summary={"error": str(error)[:200]} if error else (raw or {}))
    if d is None or status is None:
        return None
    if RANK.get(status, 0) <= RANK.get(d.status, 0) and status != "failed":
        return d
    if status == "failed" and d.status in ("delivered", "read"):
        return d
    d.status = status
    if status in ("delivered", "read") and not d.delivered_at:
        d.delivered_at = timezone.now()
    if status == "failed":
        d.last_error = (f"{provider_status}: {error}" if error else str(provider_status))[:255]
    d.save()
    return d


def retry(d):
    """Staff asked to try a failed or cancelled delivery again."""
    if d.status not in ("failed", "cancelled"):
        raise ValueError("Only failed or cancelled messages can be retried.")
    if d.event.payload.get("code") == "***":
        raise ValueError("This was a one-time code; ask the user to request a new one.")
    d.status = "retrying"
    d.max_attempts = d.attempts + 3
    d.next_attempt_at = timezone.now()
    d.last_error = ""
    d.save()
    schedule([d.pk])
    return d


def email_suppressed(user):
    """Stop e-mailing an address that bounced or complained twice in 90 days."""
    since = timezone.now() - timedelta(days=90)
    return NotificationDelivery.objects.filter(user=user, channel="email", status="failed", updated_at__gte=since,
                                               last_error__iregex=r"^(bounce|hard_bounce|complaint|spam)").count() >= 2


def message_for_test(channel, to, text, subject=""):
    return Message(channel=channel, to=to, subject=subject, text=text)
