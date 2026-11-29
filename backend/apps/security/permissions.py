"""Staff must prove a second factor before using administration endpoints (when
ESOKONI_STAFF_2FA is on - the default on a live server)."""
from django.conf import settings
from rest_framework.permissions import IsAdminUser as _DRFIsAdminUser

MESSAGE = {"detail": "Confirm your sign-in with a two-factor code first (POST /api/v1/auth/2fa/verify/).",
           "code": "two_factor_required"}


def two_factor_ok(request):
    if not getattr(settings, "ESOKONI_STAFF_2FA", False):
        return True
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated or not (user.is_staff or user.is_superuser):
        return True  # not staff: the normal permission check decides
    auth = getattr(request, "auth", None)
    if auth is not None and hasattr(auth, "get"):
        return bool(auth.get("mfa"))
    session = getattr(request, "session", None)
    return bool(session is not None and session.get("esokoni_mfa"))


class IsAdminUser(_DRFIsAdminUser):
    """Django REST framework's IsAdminUser + the two-factor check."""
    message = MESSAGE

    def has_permission(self, request, view):
        return super().has_permission(request, view) and two_factor_ok(request)
