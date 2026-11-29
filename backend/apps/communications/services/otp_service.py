"""One-time codes for phone/e-mail verification and password reset (8.3, 8.4).

* 6 digits, valid 10 minutes, only an HMAC of the code is stored;
* at most one new code per minute and 5 per hour for each account and purpose;
* 5 wrong tries and the code is dead;
* a code is tied to the phone number or e-mail address it was sent to.
"""
import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from ..models import OneTimeCode

MINUTES = 10
COOLDOWN_SECONDS = 60
MAX_PER_HOUR = 5
MAX_TRIES = 5

TITLES = {"verify_phone": "Your phone verification code", "verify_email": "Confirm your e-mail address",
          "password_reset": "Your password reset code", "staff_2fa": "Your ESOKONI staff sign-in code"}


class OTPError(ValueError):
    def __init__(self, message, retry_after=None):
        super().__init__(message)
        self.retry_after = retry_after


def _h(value):
    key = settings.SECRET_KEY.encode()
    return hmac.new(key, str(value).strip().lower().encode(), hashlib.sha256).hexdigest()


def new_code(user, purpose, channel, destination, ip=None):
    """Create a code (and retire older ones) without sending it. Returns the plain code."""
    now = timezone.now()
    recent = OneTimeCode.objects.filter(user=user, purpose=purpose, created_at__gte=now - timedelta(hours=1))
    last = recent.order_by("-created_at").first()
    if last and (now - last.created_at).total_seconds() < COOLDOWN_SECONDS:
        wait = int(COOLDOWN_SECONDS - (now - last.created_at).total_seconds()) + 1
        raise OTPError(f"Please wait {wait} seconds before asking for another code.", retry_after=wait)
    if recent.count() >= MAX_PER_HOUR:
        raise OTPError("Too many codes requested. Try again in an hour.", retry_after=3600)
    OneTimeCode.objects.filter(user=user, purpose=purpose, used_at__isnull=True, expires_at__gt=now).update(expires_at=now)
    code = f"{secrets.randbelow(10 ** 6):06d}"
    OneTimeCode.objects.create(user=user, purpose=purpose, channel=channel, destination_hash=_h(destination),
                               code_hash=_h(code), expires_at=now + timedelta(minutes=MINUTES), ip_address=ip)
    return code


def issue(user, purpose, channel, destination, ip=None):
    """Create and send a code by SMS or e-mail."""
    from .notification_service import send_direct
    code = new_code(user, purpose, channel, destination, ip)
    sent = send_direct(user, purpose, channel, {"code": code, "minutes": MINUTES, "purpose": purpose,
                                                 "title": TITLES.get(purpose, "Your ESOKONI code"),
                                                 "link": _link(purpose)}, to=destination)
    if sent is None:
        OneTimeCode.objects.filter(user=user, purpose=purpose, used_at__isnull=True).update(expires_at=timezone.now())
        raise OTPError("Codes by " + ("SMS" if channel == "sms" else "e-mail") + " are not available right now. "
                       "Please try again later.")
    return True


def _link(purpose):
    return {"verify_email": "/verify-email", "verify_phone": "/verify-phone", "password_reset": "/reset-password"}.get(purpose, "")


def check(user, purpose, code, destination=None):
    now = timezone.now()
    otp = (OneTimeCode.objects.filter(user=user, purpose=purpose, used_at__isnull=True, expires_at__gt=now)
           .order_by("-created_at").first())
    if otp is None:
        raise OTPError("The code has expired. Ask for a new one.")
    if otp.attempts >= MAX_TRIES:
        raise OTPError("Too many wrong tries. Ask for a new code.")
    if destination is not None and not hmac.compare_digest(otp.destination_hash, _h(destination)):
        raise OTPError("This code was sent to a different number or address.")
    if not hmac.compare_digest(otp.code_hash, _h(str(code or "").strip())):
        otp.attempts += 1
        otp.save(update_fields=["attempts"])
        left = MAX_TRIES - otp.attempts
        raise OTPError(f"Wrong code. {left} tries left." if left else "Too many wrong tries. Ask for a new code.")
    otp.used_at = now
    otp.save(update_fields=["used_at"])
    return otp
