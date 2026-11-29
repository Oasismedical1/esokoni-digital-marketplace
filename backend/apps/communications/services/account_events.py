"""Account notifications (8.3): welcome, verification results, password reset, new device."""
import hashlib

from django.utils import timezone

from apps.notifications.services import notify

from . import otp_service

WELCOME_BODY = ("Your marketplace for discovering opportunities, advertising products and connecting with buyers "
                "and sellers. Start exploring, create your first advertisement or set up your business storefront.")


def on_registered(user, ip=None):
    """Welcome message (in-app + e-mail). The e-mail carries the e-mail confirmation code."""
    ctx = {"minutes": otp_service.MINUTES}
    if user.email and not user.email_verified:
        try:
            ctx["code"] = otp_service.new_code(user, "verify_email", "email", user.email, ip)
        except otp_service.OTPError:
            pass
    return notify(user, "welcome", "Welcome to ESOKONI!", WELCOME_BODY, "/", context=ctx,
                  dedupe_key=f"welcome:{user.pk}")


def device_hash(user_agent):
    return hashlib.sha256(str(user_agent or "").encode()).hexdigest()[:16]


def describe_device(ua):
    ua = str(ua or "")
    low = ua.lower()
    if "dart" in low or "okhttp" in low or "esokoni" in low:
        kind = "the ESOKONI app"
    else:
        browser = next((b for b in ("Edg", "OPR", "Firefox", "Chrome", "Safari") if b in ua), "a browser")
        kind = {"Edg": "Edge", "OPR": "Opera"}.get(browser, browser)
    system = next((name for key, name in (("android", "an Android phone"), ("iphone", "an iPhone"), ("ipad", "an iPad"),
                                         ("windows", "a Windows computer"), ("mac os", "a Mac"), ("linux", "a Linux computer"))
                   if key in low), "a new device")
    return f"{kind} on {system}" if kind != "a browser" or system != "a new device" else "a new device"


def new_device_alert(user, user_agent, ip=None):
    now = timezone.localtime()
    return notify(user, "security", "New sign-in to your ESOKONI account",
                  f"Signed in with {describe_device(user_agent)} on {now:%d %b %Y at %H:%M}. "
                  "If this was not you, change your password now.",
                  "/settings/security", dedupe_key=f"newdevice:{user.pk}:{device_hash(user_agent)}:{now:%Y%m%d}")
