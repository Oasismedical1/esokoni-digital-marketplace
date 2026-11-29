"""Consent to be contacted (8.7, 8.12). History is never edited: each change is a new row."""
from ..models import CHANNELS, CommunicationConsent

PURPOSES = ("service", "marketing")


class ConsentError(ValueError):
    pass


def has_consent(user, channel, purpose):
    last = (CommunicationConsent.objects.filter(user=user, channel=channel, purpose=purpose)
            .order_by("-created_at", "-id").first())
    return bool(last and last.granted)


def record(user, channel, purpose, granted, source="settings", ip=None, note=""):
    if channel not in dict(CHANNELS) or channel == "in_app":
        raise ConsentError("Choose email, sms, whatsapp or push.")
    if purpose not in PURPOSES:
        raise ConsentError("Purpose must be service or marketing.")
    if has_consent(user, channel, purpose) == bool(granted):
        return None  # no change, no new row
    return CommunicationConsent.objects.create(user=user, channel=channel, purpose=purpose, granted=bool(granted),
                                               source=source, ip_address=ip, note=note[:200])


def summary(user):
    out = {}
    for ch in ("email", "sms", "whatsapp", "push"):
        out[ch] = {p: has_consent(user, ch, p) for p in PURPOSES}
    return out


def withdraw_all_marketing(user, source="settings", ip=None):
    n = 0
    for ch in ("email", "sms", "whatsapp", "push"):
        n += bool(record(user, ch, "marketing", False, source=source, ip=ip))
    return n
