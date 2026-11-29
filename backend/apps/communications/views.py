"""User-facing communication endpoints (8.11, 8.12, 8.10): notification centre,
preferences, consent, devices and saved-search alerts."""
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.favourites.models import SavedSearch
from apps.notifications.models import Notification

from . import catalog, selectors
from .models import CommunicationConsent, DeviceToken
from .serializers import (ConsentSerializer, DeviceSerializer, NotificationItemSerializer,
                          SavedSearchAlertSerializer)
from .services import consent_service, preferences


def _ip(request):
    from apps.administration.services.audit import client_ip
    return client_ip(request)


def _ids(request):
    raw = request.data.get("ids") if hasattr(request.data, "get") else None
    if raw is None:
        return None
    if not isinstance(raw, list):
        raw = [raw]
    return [int(i) for i in raw if str(i).isdigit()]


class Pager(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


# ---------------- notification centre ----------------

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def notifications(request):
    """?unread=1 &category=adverts|messages|payments|account_security|business|support (comma list ok)
    &q=search words &archived=1|all"""
    qs = selectors.notifications_for(request.user, request.query_params)
    pager = Pager()
    page = pager.paginate_queryset(qs, request)
    resp = pager.get_paginated_response(NotificationItemSerializer(page, many=True).data)
    resp.data["unread"] = selectors.unread_counts(request.user)["unread"]
    return resp


@api_view(["GET", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def notification_detail(request, pk):
    n = get_object_or_404(Notification, pk=pk, user=request.user)
    if request.method == "DELETE":
        n.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    if request.method == "PATCH":
        fields = []
        if "is_read" in request.data:
            n.is_read = str(request.data["is_read"]).lower() in ("1", "true", "yes")
            n.read_at = timezone.now() if n.is_read else None
            fields += ["is_read", "read_at"]
        if "is_archived" in request.data:
            n.is_archived = str(request.data["is_archived"]).lower() in ("1", "true", "yes")
            n.archived_at = timezone.now() if n.is_archived else None
            fields += ["is_archived", "archived_at"]
        if fields:
            n.save(update_fields=fields)
    elif not n.is_read:  # opening a notification marks it read
        n.is_read, n.read_at = True, timezone.now()
        n.save(update_fields=["is_read", "read_at"])
    return Response(NotificationItemSerializer(n).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mark_read(request):
    """{"ids": [1, 2, 3]}"""
    ids = _ids(request)
    if not ids:
        return Response({"detail": "Send the ids to mark as read."}, status=400)
    n = Notification.objects.filter(user=request.user, pk__in=ids, is_read=False).update(is_read=True,
                                                                                       read_at=timezone.now())
    return Response({"marked_read": n, **selectors.unread_counts(request.user)})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def mark_all_read(request):
    """Optional {"category": "payments"} to clear one menu section only."""
    qs = Notification.objects.filter(user=request.user, is_read=False)
    cat = str(request.data.get("category", "")).strip() if hasattr(request.data, "get") else ""
    if cat:
        qs = qs.filter(kind__in=catalog.kinds_in(catalog.MENU_FILTERS.get(cat, [cat])))
    n = qs.update(is_read=True, read_at=timezone.now())
    return Response({"marked_read": n, **selectors.unread_counts(request.user)})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def archive(request):
    """{"ids": [...]} ; {"ids": [...], "restore": true} brings them back."""
    ids = _ids(request)
    if not ids:
        return Response({"detail": "Send the ids to archive."}, status=400)
    restore = str(request.data.get("restore", "")).lower() in ("1", "true", "yes")
    n = Notification.objects.filter(user=request.user, pk__in=ids).update(
        is_archived=not restore, archived_at=None if restore else timezone.now())
    return Response({"changed": n})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def unread_count(request):
    return Response(selectors.unread_counts(request.user))


# ---------------- preferences ----------------

def _readiness(user):
    return {"email": bool(user.email), "email_verified": bool(getattr(user, "email_verified", False)),
            "phone_verified": bool(getattr(user, "phone_verified", False)),
            "devices": user.device_tokens.filter(is_active=True).count(),
            "whatsapp_opted_in": consent_service.has_consent(user, "whatsapp", "service")}


@api_view(["GET", "PATCH", "POST"])
@permission_classes([IsAuthenticated])
def preference_view(request):
    """GET the full table. PATCH/POST {"preferences": {"enquiries": {"sms": true}}} (or the dict alone)."""
    if request.method in ("PATCH", "POST"):
        changes = request.data.get("preferences", request.data) if hasattr(request.data, "get") else request.data
        try:
            preferences.update(request.user, dict(changes))
        except (preferences.PreferenceError, TypeError, ValueError) as exc:
            return Response({"detail": str(exc)}, status=400)
    return Response({"preferences": preferences.matrix(request.user), "consents": consent_service.summary(request.user),
                     "ready": _readiness(request.user),
                     "note": "SMS needs a verified phone number. WhatsApp messages start only after you opt in. "
                             "Security and payment messages are always sent by in-app message and e-mail."})


# ---------------- consent ----------------

@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def consents(request):
    """GET current answers + history. POST {"channel": "whatsapp", "purpose": "service", "granted": true}."""
    if request.method == "POST":
        granted = str(request.data.get("granted", "true")).lower() in ("1", "true", "yes")
        try:
            consent_service.record(request.user, request.data.get("channel"), request.data.get("purpose", "service"),
                                   granted, source="settings", ip=_ip(request))
        except consent_service.ConsentError as exc:
            return Response({"detail": str(exc)}, status=400)
    history = CommunicationConsent.objects.filter(user=request.user)[:50]
    return Response({"current": consent_service.summary(request.user),
                     "history": ConsentSerializer(history, many=True).data})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def withdraw_consent(request):
    """{"channel": "sms", "purpose": "marketing"}; {"purpose": "marketing"} alone withdraws marketing everywhere."""
    channel = request.data.get("channel")
    purpose = request.data.get("purpose", "marketing")
    if not channel and purpose == "marketing":
        n = consent_service.withdraw_all_marketing(request.user, ip=_ip(request))
        return Response({"withdrawn": n, "current": consent_service.summary(request.user)})
    try:
        row = consent_service.record(request.user, channel, purpose, False, source="settings", ip=_ip(request))
    except consent_service.ConsentError as exc:
        return Response({"detail": str(exc)}, status=400)
    return Response({"withdrawn": int(bool(row)), "current": consent_service.summary(request.user)})


# ---------------- devices ----------------

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def devices(request):
    return Response(DeviceSerializer(request.user.device_tokens.filter(is_active=True), many=True).data)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def register_device(request):
    """{"token": "<FCM token>", "platform": "android|ios|web", "device_id": "...", "app_version": "1.0.0"}
    Call after sign-in and whenever Firebase gives the app a new token."""
    ser = DeviceSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    d = ser.validated_data
    device, created = DeviceToken.objects.select_for_update().get_or_create(
        token=d["token"], defaults={"user": request.user, "platform": d.get("platform", "android"),
                                    "device_id": d.get("device_id", ""), "app_version": d.get("app_version", "")})
    if not created:  # same phone, new sign-in (maybe a different person)
        device.user = request.user
        device.platform = d.get("platform", device.platform)
        device.device_id = d.get("device_id", device.device_id)
        device.app_version = d.get("app_version", device.app_version)
        device.is_active, device.deactivated_at, device.deactivated_reason = True, None, ""
        device.save()
    if d.get("device_id"):  # an app re-install on the same device replaces the old token
        (DeviceToken.objects.filter(user=request.user, device_id=d["device_id"], is_active=True)
         .exclude(pk=device.pk).update(is_active=False, deactivated_at=timezone.now(), deactivated_reason="replaced"))
    return Response(DeviceSerializer(device).data, status=201 if created else 200)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def unregister_device(request):
    """{"token": "..."} - call when the user signs out of the app."""
    token = str(request.data.get("token") or "")
    n = DeviceToken.objects.filter(user=request.user, token=token, is_active=True).update(
        is_active=False, deactivated_at=timezone.now(), deactivated_reason="signed out")
    if not n:
        return Response({"detail": "Device not found."}, status=404)
    return Response({"detail": "This device will no longer receive notifications."})


# ---------------- saved-search alerts ----------------

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def saved_search_alerts(request):
    qs = SavedSearch.objects.filter(user=request.user)
    return Response(SavedSearchAlertSerializer(qs, many=True).data)


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def saved_search_alert_detail(request, pk):
    """{"alerts_enabled": true, "frequency": "instant|daily|weekly", "channels": ["email", "push"]}"""
    s = get_object_or_404(SavedSearch, pk=pk, user=request.user)
    ser = SavedSearchAlertSerializer(s, data=request.data, partial=True)
    ser.is_valid(raise_exception=True)
    ser.save()
    return Response(ser.data)
