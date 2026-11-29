"""Two-factor sign-in for staff.

  GET  auth/2fa/                     status
  POST auth/2fa/setup/               start authenticator set-up -> secret + otpauth:// link (show as QR code)
  POST auth/2fa/setup/confirm/       {"code"} -> switched on, 10 recovery codes shown once, verified tokens
  POST auth/2fa/send-code/           e-mail (or SMS) a code instead of using the app
  POST auth/2fa/verify/              {"code"} or {"recovery_code"} (+ optional "refresh" to retire)
                                     -> new {"access", "refresh"} marked as two-factor verified
  POST auth/2fa/recovery-codes/      new set of recovery codes (needs a verified session)
  POST auth/2fa/disable/             {"code"} (needs a verified session)
"""
import hashlib
import secrets

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.communications.auth_views import OTPThrottle
from apps.communications.services import otp_service
from apps.notifications.services import notify

from . import crypto, totp
from .models import StaffTwoFactor
from .permissions import two_factor_ok


def _is_staff(user):
    return user.is_staff or user.is_superuser


def _staff_only(request):
    if not _is_staff(request.user):
        return Response({"detail": "Two-factor sign-in is for ESOKONI staff accounts."}, status=403)
    return None


def _hash(code):
    return hashlib.sha256(("esokoni-recovery:" + code.strip().lower().replace("-", "")).encode()).hexdigest()


def _new_recovery_codes(tf):
    codes = [f"{secrets.token_hex(2)}-{secrets.token_hex(2)}" for _ in range(10)]
    tf.recovery_hashes = [_hash(c) for c in codes]
    tf.save(update_fields=["recovery_hashes"])
    return codes


def _verified_tokens(user, old_refresh=None):
    from apps.accounts.serializers import ESOKONITokenObtainPairSerializer
    refresh = ESOKONITokenObtainPairSerializer.get_token(user)
    refresh["mfa"] = True
    if old_refresh:
        try:
            from rest_framework_simplejwt.tokens import RefreshToken
            RefreshToken(old_refresh).blacklist()
        except Exception:
            pass
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def _confirmed(user):
    return StaffTwoFactor.objects.filter(user=user, confirmed_at__isnull=False).first()


def _email_dest(user):
    from apps.communications.services.sms_service import default_prefix, normalize_phone
    if getattr(user, "phone_verified", False) and user.phone_number and getattr(settings, "ESOKONI_2FA_SMS", True):
        return "sms", normalize_phone(user.phone_number, default_prefix())
    return "email", user.email


def _ip(request):
    from apps.administration.services.audit import client_ip
    return client_ip(request)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def status_view(request):
    u = request.user
    tf = StaffTwoFactor.objects.filter(user=u).first()
    return Response({
        "required": bool(_is_staff(u) and getattr(settings, "ESOKONI_STAFF_2FA", False)),
        "authenticator_enabled": bool(tf and tf.confirmed_at),
        "recovery_codes_left": len(tf.recovery_hashes) if tf and tf.confirmed_at else 0,
        "verified_now": bool(request.auth and hasattr(request.auth, "get") and request.auth.get("mfa")),
        "methods": ["authenticator", "code_by_message", "recovery_code"] if tf and tf.confirmed_at
        else ["code_by_message"],
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def setup(request):
    denied = _staff_only(request)
    if denied:
        return denied
    tf = StaffTwoFactor.objects.filter(user=request.user).first()
    if tf and tf.confirmed_at and not two_factor_ok(request):
        return Response({"detail": "Verify with your current code before setting up a new authenticator."}, status=403)
    secret = totp.new_secret()
    if tf is None:
        tf = StaffTwoFactor(user=request.user)
    tf.secret_encrypted = crypto.encrypt(secret)
    tf.confirmed_at = None
    tf.last_step = 0
    tf.save()
    return Response({"secret": secret, "otpauth_uri": totp.provisioning_uri(secret, request.user.email),
                     "detail": "Scan the QR code (or type the secret) in your authenticator app, then send the 6-digit code to setup/confirm/."})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([OTPThrottle])
@transaction.atomic
def setup_confirm(request):
    denied = _staff_only(request)
    if denied:
        return denied
    tf = StaffTwoFactor.objects.select_for_update().filter(user=request.user).first()
    if tf is None:
        return Response({"detail": "Start with setup/ first."}, status=400)
    step = totp.verify(crypto.decrypt(tf.secret_encrypted), request.data.get("code"), tf.last_step)
    if step is None:
        return Response({"detail": "That code is not right. Check the time on your phone and try again."}, status=400)
    tf.confirmed_at = timezone.now()
    tf.last_step = step
    tf.last_used_at = timezone.now()
    tf.save()
    codes = _new_recovery_codes(tf)
    notify(request.user, "security", "Two-factor sign-in switched on",
           "Your ESOKONI staff account now asks for an authenticator code when you sign in.", "/settings/security")
    return Response({"recovery_codes": codes,
                     "detail": "Save these recovery codes somewhere safe. Each works once if you lose your phone.",
                     **_verified_tokens(request.user, request.data.get("refresh"))})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([OTPThrottle])
def send_code(request):
    denied = _staff_only(request)
    if denied:
        return denied
    if not getattr(settings, "ESOKONI_2FA_MESSAGE_CODES", True):
        return Response({"detail": "Use your authenticator app."}, status=400)
    channel, dest = _email_dest(request.user)
    try:
        otp_service.issue(request.user, "staff_2fa", channel, dest, ip=_ip(request))
    except otp_service.OTPError as exc:
        data = {"detail": str(exc)}
        if exc.retry_after:
            data["retry_after"] = exc.retry_after
        return Response(data, status=429 if exc.retry_after else 400)
    from apps.communications.providers.base import mask
    return Response({"detail": f"Code sent by {'SMS' if channel == 'sms' else 'e-mail'} to {mask(dest)}."})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([OTPThrottle])
@transaction.atomic
def verify(request):
    denied = _staff_only(request)
    if denied:
        return denied
    user = request.user
    code = str(request.data.get("code") or "").strip()
    recovery = str(request.data.get("recovery_code") or "").strip()
    tf = StaffTwoFactor.objects.select_for_update().filter(user=user, confirmed_at__isnull=False).first()
    ok, how = False, ""
    if recovery and tf:
        h = _hash(recovery)
        if h in tf.recovery_hashes:
            tf.recovery_hashes = [x for x in tf.recovery_hashes if x != h]
            tf.save(update_fields=["recovery_hashes"])
            ok, how = True, "recovery code"
    elif code and tf:
        step = totp.verify(crypto.decrypt(tf.secret_encrypted), code, tf.last_step)
        if step is not None:
            tf.last_step, tf.last_used_at = step, timezone.now()
            tf.save(update_fields=["last_step", "last_used_at"])
            ok, how = True, "authenticator"
    if not ok and code and getattr(settings, "ESOKONI_2FA_MESSAGE_CODES", True):
        try:
            otp_service.check(user, "staff_2fa", code)
            ok, how = True, "message code"
        except otp_service.OTPError:
            pass
    from apps.administration.models import AccountEvent
    if not ok:
        AccountEvent.objects.create(user=user, email_tried=user.email, kind="login_failed", device="mfa",
                                    detail="wrong two-factor code", ip_address=_ip(request))
        return Response({"detail": "That code is not right or has expired."}, status=400)
    AccountEvent.objects.create(user=user, email_tried=user.email, kind="login_ok", device="mfa",
                                detail=f"two-factor passed ({how})", ip_address=_ip(request))
    if how == "recovery code":
        notify(user, "security", "A recovery code was used",
               f"One of your two-factor recovery codes was used to sign in. {len(tf.recovery_hashes)} left. "
               "If this was not you, contact the ESOKONI administrator now.", "/settings/security")
    if hasattr(request, "session"):
        try:
            request.session["esokoni_mfa"] = True
        except Exception:
            pass
    return Response({"verified_with": how, **_verified_tokens(user, request.data.get("refresh"))})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def recovery_codes(request):
    denied = _staff_only(request)
    if denied:
        return denied
    tf = _confirmed(request.user)
    if tf is None:
        return Response({"detail": "Set up an authenticator first."}, status=400)
    if not two_factor_ok(request) or not (request.auth and request.auth.get("mfa")):
        return Response({"detail": "Verify with a two-factor code first."}, status=403)
    return Response({"recovery_codes": _new_recovery_codes(tf)})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([OTPThrottle])
def disable(request):
    denied = _staff_only(request)
    if denied:
        return denied
    tf = _confirmed(request.user)
    if tf is None:
        return Response({"detail": "The authenticator is not switched on."}, status=400)
    if not (request.auth and hasattr(request.auth, "get") and request.auth.get("mfa")):
        return Response({"detail": "Verify with a two-factor code first."}, status=403)
    if totp.verify(crypto.decrypt(tf.secret_encrypted), request.data.get("code"), tf.last_step) is None:
        return Response({"detail": "Enter a current code from the app to switch it off."}, status=400)
    tf.delete()
    notify(request.user, "security", "Authenticator app removed",
           "Two-factor codes will now come by e-mail or SMS. If this was not you, contact the administrator now.",
           "/settings/security")
    return Response({"detail": "Authenticator removed. Codes by e-mail/SMS still protect your account."})
