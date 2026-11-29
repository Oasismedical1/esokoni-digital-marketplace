"""Communication preferences (8.12): one switch per category and channel."""
from django.db import transaction

from .. import catalog
from ..models import CHANNELS, CommunicationPreference

CHANNEL_NAMES = [c for c, _ in CHANNELS]


class PreferenceError(ValueError):
    pass


def _rows(user):
    return {(p.category, p.channel): p.enabled for p in CommunicationPreference.objects.filter(user=user)}


def _legacy(user):
    """The older per-topic switches (apps.notifications) still count: e-mail master switch."""
    from apps.notifications.models import NotificationPreference
    return NotificationPreference.objects.filter(user=user).first()


def enabled_channels(user, category):
    rows = {ch: on for (cat, ch), on in _rows(user).items() if cat == category}
    legacy = _legacy(user)
    out = set()
    for ch in CHANNEL_NAMES:
        available, default, locked = catalog.default_for(category, ch)
        if not available:
            continue
        on = True if locked else rows.get(ch, default)
        if ch == "email" and not locked and legacy is not None and not legacy.email:
            on = False
        if on:
            out.add(ch)
    return out


def matrix(user):
    rows = _rows(user)
    legacy = _legacy(user)
    out = []
    for cat, (label, spec) in catalog.CATEGORIES.items():
        if cat == "staff" and not user.is_staff:
            continue
        chans = {}
        for ch in CHANNEL_NAMES:
            available, default, locked = catalog.default_for(cat, ch)
            if not available:
                chans[ch] = {"available": False, "enabled": False, "locked": False}
                continue
            on = True if locked else rows.get((cat, ch), default)
            if ch == "email" and not locked and legacy is not None and not legacy.email:
                on = False
            chans[ch] = {"available": True, "enabled": on, "locked": locked}
        out.append({"category": cat, "label": label, "channels": chans})
    return out


@transaction.atomic
def update(user, changes):
    """changes: {"enquiries": {"sms": true, "email": false}, ...}"""
    if not isinstance(changes, dict) or not changes:
        raise PreferenceError("Send the settings to change, e.g. {\"enquiries\": {\"sms\": true}}.")
    done = []
    for cat, chans in changes.items():
        if cat not in catalog.CATEGORIES or not isinstance(chans, dict):
            raise PreferenceError(f"Unknown category '{cat}'.")
        for ch, value in chans.items():
            available, _default, locked = catalog.default_for(cat, ch)
            if not available:
                raise PreferenceError(f"{catalog.CATEGORIES[cat][0]} is not sent by {ch}.")
            on = value if isinstance(value, bool) else str(value).lower() in ("1", "true", "yes", "on")
            if locked and not on:
                raise PreferenceError(f"{catalog.CATEGORIES[cat][0]} by {ch} is an essential service message "
                                      "and cannot be switched off.")
            CommunicationPreference.objects.update_or_create(user=user, category=cat, channel=ch,
                                                             defaults={"enabled": on})
            done.append((cat, ch, on))
    if any(ch == "email" and on for _c, ch, on in done):
        legacy = _legacy(user)
        if legacy is not None and not legacy.email:  # turning e-mail back on in the new screen wins
            legacy.email = True
            legacy.save(update_fields=["email"])
    return done
