"""Verification and password recovery (8.3, 8.4):
  POST auth/verify-email/request/   POST auth/verify-email/confirm/   {"code"}
  POST auth/verify-phone/request/   {"phone_number"?}  POST auth/verify-phone/confirm/ {"code", "phone_number"?}
  POST auth/password-reset/request/ {"email"} or {"phone_number"}
  POST auth/password-reset/confirm/ {"email"|"phone_number", "code", "new_password", "new_password_confirm"}
Password-reset answers never reveal whether an account exists."""
from django.contrib.auth import get_user_model
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError
from django.db import transaction
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle

from apps.notifications.services import notify

from .services import otp_service
from .services.sms_service import default_prefix, normalize_phone

User = get_user_model()
GENERIC = {"detail": "If the details match an ESOKONI account, a code has been sent. It is valid for 10 minutes."}


class OTPThrottle(SimpleRateThrottle):
    """Per IP address, for every code and password-reset endpoint together (rate: "otp" in settings)."""
    scope = "otp"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


def _ip(request):
    from apps.administration.services.audit import client_ip
    return client_ip(request)


def _fail(exc):
    data = {"detail": str(exc)}
    if getattr(exc, "retry_after", None):
        data["retry_after"] = exc.retry_after
    return Response(data, status=429 if getattr(exc, "retry_after", None) else 400)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([OTPThrottle])
def verify_email_request(request):
    u = request.user
    if u.email_verified:
        return Response({"detail": "Your e-mail address is already confirmed."}, status=400)
    try:
        otp_service.issue(u, "verify_email", "email", u.email, ip=_ip(request))
    except otp_service.OTPError as exc:
        return _fail(exc)
    return Response({"detail": f"We sent a code to {u.email}. It is valid for 10 minutes."})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([OTPThrottle])
def verify_email_confirm(request):
    u = request.user
    try:
        otp_service.check(u, "verify_email", request.data.get("code"), destination=u.email)
    except otp_service.OTPError as exc:
        return _fail(exc)
    u.email_verified = True
    u.save(update_fields=["email_verified"])
    notify(u, "account", "Your e-mail address is confirmed", "Thank you. Your ESOKONI account is confirmed.",
           "/account", channels=[])
    return Response({"detail": "E-mail address confirmed.", "email_verified": True})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([OTPThrottle])
def verify_phone_request(request):
    """Sends an SMS code to the account phone, or to a new number the user wants to use."""
    u = request.user
    phone = normalize_phone(request.data.get("phone_number") or u.phone_number, default_prefix())
    if not phone:
        return Response({"detail": "Enter a valid phone number, e.g. 0772 123456."}, status=400)
    current = normalize_phone(u.phone_number, default_prefix())
    if phone == current and u.phone_verified:
        return Response({"detail": "This phone number is already verified."}, status=400)
    try:
        otp_service.issue(u, "verify_phone", "sms", phone, ip=_ip(request))
    except otp_service.OTPError as exc:
        return _fail(exc)
    from .providers.base import mask
    return Response({"detail": f"We sent a code by SMS to {mask(phone)}. It is valid for 10 minutes."})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([OTPThrottle])
def verify_phone_confirm(request):
    u = request.user
    phone = normalize_phone(request.data.get("phone_number") or u.phone_number, default_prefix())
    try:
        otp_service.check(u, "verify_phone", request.data.get("code"), destination=phone)
    except otp_service.OTPError as exc:
        return _fail(exc)
    changed = phone != normalize_phone(u.phone_number, default_prefix())
    u.phone_number = phone if changed else u.phone_number
    u.phone_verified = True
    u.save(update_fields=["phone_number", "phone_verified"])
    if changed:
        try:
            from apps.administration.services.risk import on_contact_change
            on_contact_change(u, "phone number (verified by SMS)", _ip(request))
        except Exception:
            pass
    notify(u, "account", "Your phone number is verified", "You can now receive SMS alerts if you switch them on.",
           "/settings/communication", channels=[])
    return Response({"detail": "Phone number verified.", "phone_verified": True, "phone_number": u.phone_number})


def _find(request):
    email = str(request.data.get("email") or "").strip()
    phone = str(request.data.get("phone_number") or "").strip()
    if email:
        return User.objects.filter(email__iexact=email, is_active=True).first(), "email"
    if phone:
        norm = normalize_phone(phone, default_prefix())
        if not norm:
            return None, "sms"
        local = "0" + norm[4:] if norm.startswith("+256") else norm
        candidates = User.objects.filter(is_active=True, phone_verified=True, phone_number__in=[norm, local, norm[1:]])
        return (candidates.first() if candidates.count() == 1 else None), "sms"
    return None, ""


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([OTPThrottle])
def password_reset_request(request):
    user, channel = _find(request)
    if not channel:
        return Response({"detail": "Enter your e-mail address or verified phone number."}, status=400)
    if user is not None:
        dest = user.email if channel == "email" else normalize_phone(user.phone_number, default_prefix())
        try:
            otp_service.issue(user, "password_reset", channel, dest, ip=_ip(request))
        except otp_service.OTPError:
            pass  # same answer either way
    return Response(GENERIC)


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([OTPThrottle])
@transaction.atomic
def password_reset_confirm(request):
    user, _channel = _find(request)
    bad = Response({"detail": "The code is wrong or has expired."}, status=400)
    if user is None:
        return bad
    new, again = request.data.get("new_password") or "", request.data.get("new_password_confirm") or ""
    if new != again:
        return Response({"new_password_confirm": ["The two passwords do not match."]}, status=400)
    try:
        password_validation.validate_password(new, user)
    except ValidationError as exc:
        return Response({"new_password": list(exc.messages)}, status=400)
    try:
        otp_service.check(user, "password_reset", request.data.get("code"))
    except otp_service.OTPError as exc:
        return Response({"detail": str(exc)}, status=400)
    user.set_password(new)
    user.save(update_fields=["password"])
    try:  # sign out everywhere
        from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
        for t in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=t)
    except Exception:
        pass
    try:
        from apps.administration.models import AccountEvent
        AccountEvent.objects.create(user=user, kind="password_changed", detail="reset with code", ip_address=_ip(request))
    except Exception:
        pass
    notify(user, "security", "Your password was reset",
           "Your ESOKONI password was just reset and you were signed out on all devices. "
           "If this was not you, contact ESOKONI support immediately.", "/settings/security")
    return Response({"detail": "Password changed. Sign in with your new password."})
