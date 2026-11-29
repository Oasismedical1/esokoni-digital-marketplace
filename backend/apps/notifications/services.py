"""One place to create notifications.

Every module calls notify(). Since Stage 8 the communications app decides the channels
(in-app, e-mail, SMS, WhatsApp, push) from the user's preferences and consent, writes
the delivery records in the same transaction, and sends them in the background.
Callers never talk to an e-mail or SMS provider themselves.
"""
from .models import KIND_SWITCH, NotificationPreference


def notify(user, kind, title, body="", link="", *, context=None, dedupe_key=None, channels=None):
    """context: extra details for e-mail/SMS wording (never shown in the notification centre).
    dedupe_key: the same key is only ever notified once (e.g. "listing-expiring:12:2026-12-01:7").
    channels: limit the optional external channels for this one message (essential ones still go)."""
    if user is None:
        return None
    pref = NotificationPreference.objects.filter(user=user).first()
    switch = KIND_SWITCH.get(kind)
    if pref and switch and not getattr(pref, switch):
        return None  # the user turned this kind off
    try:  # optional wording set by admins (Stage 7)
        from apps.administration.models import NotificationTemplate
        tpl = NotificationTemplate.objects.filter(kind=kind, is_active=True).first()
        if tpl:
            title = tpl.title.format(title=title, body=body, link=link)
            body = tpl.body.format(title=title, body=body, link=link)
    except (KeyError, IndexError, ValueError):
        pass
    from apps.communications.services.notification_service import create
    return create(user, kind, title, body, link, context=context, dedupe_key=dedupe_key, channels=channels)
