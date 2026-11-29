from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.categories.models import Category
from apps.listings.models import Listing
from apps.listings.serializers import ListingCardSerializer
from apps.notifications.models import NotificationPreference
from apps.notifications.serializers import NotificationPreferenceSerializer
from apps.sellers.serializers import SellerMeSerializer
from apps.sellers.views import profile_for

from .models import BlockedUser, RecentlyViewed

User = get_user_model()
CARD = ("category", "district", "town", "locality", "seller", "business")


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser, MultiPartParser, FormParser])
def me(request):
    """Buyer profile: the same personal details as the seller profile, plus
    preferred categories and notification settings. One account does both."""
    profile = profile_for(request.user)
    pref, _ = NotificationPreference.objects.get_or_create(user=request.user)
    if request.method == "PATCH":
        raw = request.data
        if hasattr(raw, "getlist"):  # form data
            cats = raw.getlist("preferred_categories") if "preferred_categories" in raw else None
            notif = None
            data = {k: raw.get(k) for k in raw.keys() if k not in ("preferred_categories", "notifications")}
        else:  # JSON
            data = dict(raw)
            cats = data.pop("preferred_categories", None)
            notif = data.pop("notifications", None)
        ser = SellerMeSerializer(profile, data=data, partial=True, context={"request": request})
        ser.is_valid(raise_exception=True)
        ser.save()
        if cats is not None:
            ids = [int(c) for c in (cats if isinstance(cats, list) else [cats]) if str(c).isdigit()]
            profile.preferred_categories.set(Category.objects.filter(id__in=ids, is_active=True)[:20])
        if isinstance(notif, dict):
            nser = NotificationPreferenceSerializer(pref, data=notif, partial=True)
            nser.is_valid(raise_exception=True)
            nser.save()
    data = SellerMeSerializer(profile, context={"request": request}).data
    data["preferred_categories"] = [{"id": c.id, "name": c.name, "slug": c.slug} for c in profile.preferred_categories.all()]
    data["notifications"] = NotificationPreferenceSerializer(pref).data
    data["is_active"] = request.user.is_active
    return Response(data)


@api_view(["GET", "DELETE"])
@permission_classes([IsAuthenticated])
def recently_viewed(request):
    """GET the history (live adverts only), DELETE to clear it."""
    if request.method == "DELETE":
        RecentlyViewed.objects.filter(user=request.user).delete()
        return Response(status=204)
    ids = list(RecentlyViewed.objects.filter(user=request.user).values_list("listing_id", flat=True)[:50])
    by_id = {l.id: l for l in Listing.objects.live().filter(id__in=ids).select_related(*CARD).prefetch_related("photos")}
    items = [by_id[i] for i in ids if i in by_id]
    return Response(ListingCardSerializer(items, many=True, context={"request": request}).data)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def recently_viewed_remove(request, public_reference):
    RecentlyViewed.objects.filter(user=request.user, listing__public_reference=public_reference).delete()
    return Response(status=204)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def blocked(request):
    if request.method == "GET":
        rows = BlockedUser.objects.filter(blocker=request.user).select_related("blocked")
        return Response([{"user_id": b.blocked_id, "name": b.blocked.first_name, "blocked_at": b.created_at} for b in rows])
    uid = request.data.get("user_id")
    if not str(uid or "").isdigit():
        return Response({"user_id": ["Give the id of the person to block."]}, status=400)
    other = get_object_or_404(User, pk=int(uid))
    if other.id == request.user.id:
        return Response({"detail": "You cannot block yourself."}, status=400)
    if other.is_staff:
        return Response({"detail": "ESOKONI staff cannot be blocked."}, status=400)
    BlockedUser.objects.get_or_create(blocker=request.user, blocked=other)
    return Response({"blocked": True, "user_id": other.id}, status=201)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def unblock(request, user_id):
    BlockedUser.objects.filter(blocker=request.user, blocked_id=user_id).delete()
    return Response(status=204)
