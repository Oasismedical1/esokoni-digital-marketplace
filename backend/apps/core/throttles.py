from rest_framework.throttling import SimpleRateThrottle


class _PerUserOrIP(SimpleRateThrottle):
    """Counts per signed-in user, or per IP address for guests.
    Rates live in settings REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']."""

    def get_cache_key(self, request, view):
        ident = request.user.pk if request.user and request.user.is_authenticated else self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}


class InquiryThrottle(_PerUserOrIP):
    scope = "inquiry"


class ContactRevealThrottle(_PerUserOrIP):
    scope = "contact_reveal"


class UploadThrottle(_PerUserOrIP):
    scope = "uploads"


class ReportThrottle(_PerUserOrIP):
    scope = "reports"
