"""Provider plumbing shared by every channel.

A provider only knows how to hand one message to one outside service. It never decides
who gets what - that is the notification service's job - so a gateway can be swapped by
changing one setting.
"""
import json
import logging
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from django.conf import settings

log = logging.getLogger("esokoni.communications")

# Messages "sent" by the console providers, newest last. Tests read this; it is capped.
OUTBOX = []


@dataclass
class Message:
    channel: str
    to: object                      # e-mail address, phone number, or a list of device tokens
    subject: str = ""
    text: str = ""
    html: str = ""
    data: dict = field(default_factory=dict)          # push data / WhatsApp template details
    reference: str = ""                               # our own id, sent where the provider allows


@dataclass
class Result:
    ok: bool
    message_id: str = ""
    status: str = "sent"            # what the provider said; "sent" means accepted, not delivered
    temporary: bool = False         # True = worth retrying (timeout, 5xx, rate limit)
    error: str = ""
    http_status: int = None
    summary: dict = field(default_factory=dict)
    invalid_tokens: list = field(default_factory=list)  # push only


class Provider:
    name = "base"
    channel = ""

    def configured(self):
        """Are the credentials present? (Never returns the credentials.)"""
        return True

    def send(self, message):  # pragma: no cover - interface
        raise NotImplementedError


class ConsoleProvider(Provider):
    """For development and tests: prints the message and keeps it in OUTBOX. Never use live."""
    name = "console"

    def __init__(self, channel):
        self.channel = channel

    def send(self, message):
        import uuid
        mid = f"console-{uuid.uuid4().hex[:16]}"
        OUTBOX.append(message)
        del OUTBOX[:-200]
        log.info("[%s console] to=%s %s", self.channel, message.to, (message.subject or message.text)[:120])
        return Result(ok=True, message_id=mid, status="sent", summary={"console": True})


def http_json(method, url, payload=None, headers=None, form=None, timeout=None):
    """Small JSON-over-HTTPS helper (standard library only).
    Returns (http_status or None, parsed body or text, temporary_error_bool, error_text)."""
    timeout = timeout or getattr(settings, "COMMS_HTTP_TIMEOUT", 20)
    hdrs = {"Accept": "application/json"}
    hdrs.update(headers or {})
    data = None
    if form is not None:
        import urllib.parse
        data = urllib.parse.urlencode(form, doseq=True).encode()
        hdrs.setdefault("Content-Type", "application/x-www-form-urlencoded")
    elif payload is not None:
        data = json.dumps(payload).encode()
        hdrs.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=data, method=method, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return resp.status, _parse(raw), False, ""
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace") if exc.fp else ""
        temporary = exc.code == 429 or exc.code >= 500
        return exc.code, _parse(raw), temporary, f"HTTP {exc.code}"
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError) as exc:
        return None, None, True, f"network: {getattr(exc, 'reason', exc)}"[:200]


def _parse(raw):
    try:
        return json.loads(raw) if raw else {}
    except ValueError:
        return raw[:500]


def mask(value):
    """+256772123456 -> +2567******56 ; jane@example.com -> j***@example.com"""
    value = str(value or "")
    if "@" in value:
        name, _, domain = value.partition("@")
        return (name[:1] + "***@" + domain)[:60]
    if len(value) <= 6:
        return "*" * len(value)
    return (value[:5] + "*" * (len(value) - 7) + value[-2:])[:60]


def get_provider(channel):
    """The provider for a channel, after the admin switch in ProviderConfiguration.
    Returns None when the channel is switched off."""
    from ..models import ProviderConfiguration
    from . import email_provider, push_provider, sms_provider, whatsapp_provider
    cfg = ProviderConfiguration.objects.filter(channel=channel).first()
    if cfg and not cfg.is_enabled:
        return None
    name = (cfg.provider if cfg and cfg.provider else
            getattr(settings, f"COMMS_{channel.upper()}_PROVIDER", "disabled")).strip().lower()
    if name in ("", "disabled", "off", "none"):
        return None
    if name == "console":
        return ConsoleProvider(channel)
    options = dict(cfg.options) if cfg else {}
    sender = cfg.sender_id if cfg else ""
    factories = {
        "email": {"django": email_provider.DjangoEmailProvider, "smtp": email_provider.DjangoEmailProvider},
        "sms": {"africastalking": sms_provider.AfricasTalkingProvider},
        "whatsapp": {"meta": whatsapp_provider.MetaCloudProvider, "cloud_api": whatsapp_provider.MetaCloudProvider},
        "push": {"fcm": push_provider.FCMProvider},
    }
    factory = factories.get(channel, {}).get(name)
    if factory is None:
        log.error("Unknown %s provider '%s' - channel switched off", channel, name)
        return None
    return factory(sender_id=sender, options=options)
