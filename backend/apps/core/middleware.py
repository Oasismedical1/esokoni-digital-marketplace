import json

from django.http import HttpResponse

# Keep working during maintenance: staff tools, sign-in, health check and payment
# notifications (payments must never be lost).
ALLOWED_PREFIXES = ("/admin/", "/api/v1/admin/", "/api/v1/auth/", "/api/v1/health/", "/api/v1/platform/",
                    "/api/v1/billing/pesapal/", "/api/v1/billing/flutterwave/", "/api/v1/communications/webhooks/", "/api/schema/", "/api/docs/", "/static/")


class MaintenanceModeMiddleware:
    """When the 'maintenance_mode' platform setting is on, the public API answers 503."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.startswith(ALLOWED_PREFIXES):
            try:
                from apps.administration.services.platform import get
                on = bool(get("maintenance_mode", False))
            except Exception:  # database not ready
                on = False
            if on:
                from apps.administration.services.platform import get
                body = {"detail": get("maintenance_message", "ESOKONI is being updated."), "maintenance": True}
                resp = HttpResponse(json.dumps(body), status=503, content_type="application/json")
                resp["Retry-After"] = "600"
                return resp
        return self.get_response(request)
