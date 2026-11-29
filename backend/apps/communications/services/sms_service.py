"""SMS messages (8.8). Numbers are normalised to international format (+256...)."""
import re

from ..providers.base import Message, mask
from . import template_service


def normalize_phone(raw, default_prefix="256"):
    digits = re.sub(r"[^\d+]", "", str(raw or ""))
    if not digits:
        return ""
    if digits.startswith("+"):
        num = "+" + digits[1:].replace("+", "")
    elif digits.startswith("00"):
        num = "+" + digits[2:]
    elif digits.startswith(default_prefix):
        num = "+" + digits
    elif digits.startswith("0"):
        num = f"+{default_prefix}{digits[1:]}"
    elif len(digits) == 9:
        num = f"+{default_prefix}{digits}"
    else:
        num = "+" + digits
    return num if 10 <= len(num) <= 16 else ""


def default_prefix():
    try:
        from apps.locations.models import Country
        c = Country.objects.filter(is_active=True).order_by("sort_order", "id").first()
        return (c.phone_prefix or "256").lstrip("+") if c else "256"
    except Exception:
        return "256"


def build(d, ctx):
    phone = normalize_phone(ctx.get("to") or d.user.phone_number, default_prefix())
    if not phone:
        return None, "", "No valid phone number"
    words = template_service.render(d.event.event_type, "sms", ctx)
    return Message(channel="sms", to=phone, text=words["text"]), mask(phone), ""
