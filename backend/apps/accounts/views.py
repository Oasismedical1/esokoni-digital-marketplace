from django.contrib.auth import get_user_model
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.tokens import RefreshToken, TokenError
from .serializers import RegisterSerializer, UserSummarySerializer, ESOKONITokenObtainPairSerializer

User = get_user_model()

class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]
    throttle_scope = "registration"

class LoginView(TokenObtainPairView):
    serializer_class = ESOKONITokenObtainPairSerializer
    permission_classes = [permissions.AllowAny]
    throttle_scope = "login"
    def post(self, request, *args, **kwargs):
        """Sign-ins are recorded for security monitoring (Stage 7 risk checks)."""
        email = str(request.data.get("email") or "").strip().lower()
        try:
            response = super().post(request, *args, **kwargs)
        except Exception:
            _record_login(request, email, ok=False)
            raise
        _record_login(request, email, ok=response.status_code == 200)
        return response

class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def get(self, request):
        return Response({"user": UserSummarySerializer(request.user).data})

class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    def post(self, request):
        refresh_token = request.data.get("refresh")
        _forget_device(request)
        if not refresh_token:
            return Response({"detail": "Refresh token is required."}, status=400)
        try:
            RefreshToken(refresh_token).blacklist()
        except TokenError:
            return Response({"detail": "Invalid or expired refresh token."}, status=400)
        return Response({"detail": "Logged out successfully."}, status=200)
# ---- Buyer experience: change password ----
from django.contrib.auth import password_validation as _pv
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken as _Black, OutstandingToken as _Outstanding


class ChangePasswordView(APIView):
    """POST old_password, new_password, new_password_confirm.
    Signs the user out everywhere else and returns fresh tokens."""
    permission_classes = [permissions.IsAuthenticated]
    throttle_scope = "login"

    def post(self, request):
        user = request.user
        old = request.data.get("old_password") or ""
        new = request.data.get("new_password") or ""
        confirm = request.data.get("new_password_confirm") or ""
        if not user.check_password(old):
            return Response({"old_password": ["Current password is incorrect."]}, status=400)
        if new != confirm:
            return Response({"new_password_confirm": ["Passwords do not match."]}, status=400)
        try:
            _pv.validate_password(new, user)
        except Exception as exc:  # django ValidationError
            return Response({"new_password": list(getattr(exc, "messages", [str(exc)]))}, status=400)
        user.set_password(new)
        user.save(update_fields=["password"])
        for tok in _Outstanding.objects.filter(user=user):
            _Black.objects.get_or_create(token=tok)
        try:
            from apps.notifications.services import notify
            notify(user, "security", "Your password was changed",
                   "If this was not you, reset your password immediately and contact ESOKONI support.")
        except Exception:
            pass
        refresh = RefreshToken.for_user(user)
        return Response({"detail": "Password changed. Other devices have been signed out.",
                         "refresh": str(refresh), "access": str(refresh.access_token)})


def _record_login(request, email, ok):
    try:
        from apps.administration.services.audit import client_ip
        from apps.administration.services.risk import on_login
        user = User.objects.filter(email__iexact=email).first() if email else None
        on_login(user, email, ok, client_ip(request), request.META.get("HTTP_USER_AGENT", ""))
    except Exception:  # monitoring must never block sign-in
        pass


def _forget_device(request):
    """Signing out of the app stops push notifications to that phone (Stage 8)."""
    token = str(request.data.get("device_token") or "")
    if not token:
        return
    try:
        from django.utils import timezone
        from apps.communications.models import DeviceToken
        DeviceToken.objects.filter(user=request.user, token=token).update(
            is_active=False, deactivated_at=timezone.now(), deactivated_reason="signed out")
    except Exception:
        pass
