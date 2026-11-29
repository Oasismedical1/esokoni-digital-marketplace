"""Platform settings controlled by administrators (Stage 7.11).
Each key has a default here; staff override it in the database. Code reads it with get()."""
from django.conf import settings as dj
from django.core.cache import cache

CACHE_KEY = "esokoni-platform-settings"

# key: (default, description, sensitive, public)
DEFINITIONS = {
    "platform_name": ("ESOKONI", "Marketplace name shown to users", False, True),
    "logo_url": ("", "Address of the logo image", False, True),
    "contact_email": ("support@esokoni.ug", "Support email shown to users", False, True),
    "contact_phone": ("", "Support phone shown to users", False, True),
    "contact_whatsapp": ("", "Support WhatsApp number", False, True),
    "supported_countries": (["UG"], "Country codes where ESOKONI operates", True, True),
    "default_currency": ("UGX", "Default currency", True, True),
    "listing_days": (None, "How many days an advert stays up (empty = server setting, normally 30)", True, False),
    "auto_approve": (None, "Publish adverts without moderator review (empty = server setting)", True, False),
    "min_photos": (None, "Minimum photos per advert (empty = server setting)", False, False),
    "maintenance_mode": (False, "Show a maintenance message and pause the public API", True, True),
    "maintenance_message": ("ESOKONI is being updated. Please try again shortly.", "Maintenance message", False, True),
    "complaint_response_hours": (48, "Target hours for a first reply on complaints", False, True),
    "verification_valid_days": (None, "How long identity verification lasts (empty = server setting, 730)", True, False),
    "risk_failed_login_limit": (5, "Failed sign-ins in an hour that raise a risk alert", False, False),
    "retention_notifications_days": (180, "Delete read notifications after this many days", True, False),
    "retention_history_days": (180, "Delete browsing history after this many days", True, False),
    "gateway_fee_percent": ({"pesapal": 3.5, "flutterwave": 3.5, "mtn_code": 0, "airtel_code": 0},
                            "Estimated provider fee % per payment method (for net revenue reports)", True, False),
}


def _load():
    data = cache.get(CACHE_KEY)
    if data is None:
        from ..models import PlatformSetting
        data = {s.key: s.value for s in PlatformSetting.objects.all()}
        cache.set(CACHE_KEY, data, 60)
    return data


def get(key, fallback=None):
    stored = _load()
    if key in stored and stored[key] is not None and stored[key] != "":
        return stored[key]
    default = DEFINITIONS.get(key, (fallback,))[0]
    return fallback if default is None else default


def set_value(key, value, user):
    from ..models import PlatformSetting
    obj, _ = PlatformSetting.objects.get_or_create(key=key)
    old = obj.value
    obj.value = value
    obj.updated_by = user
    obj.save()
    cache.delete(CACHE_KEY)
    return old


def all_settings(public_only=False):
    out = {}
    for key, (default, desc, sensitive, public) in DEFINITIONS.items():
        if public_only and not public:
            continue
        out[key] = {"value": get(key), "default": default, "description": desc, "sensitive": sensitive}
    return out


def listing_days():
    return int(get("listing_days", getattr(dj, "ESOKONI_LISTING_DAYS", 30)))


def auto_approve():
    return bool(get("auto_approve", getattr(dj, "ESOKONI_AUTO_APPROVE", False)))
