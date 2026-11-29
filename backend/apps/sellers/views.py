from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes, permission_classes, throttle_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import UserProfile
from apps.core.throttles import UploadThrottle
from apps.listings.images import ImageRejected, process_upload
from apps.listings.models import Listing
from apps.listings.serializers import ListingCardSerializer
from apps.listings.views import managed_business_ids

from .serializers import SellerMeSerializer, SellerPublicSerializer

User = get_user_model()


def profile_for(user):
    profile, _ = UserProfile.objects.get_or_create(user=user, defaults={"display_name": user.full_name})
    return profile


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
@parser_classes([JSONParser, MultiPartParser, FormParser])
def me(request):
    profile = profile_for(request.user)
    if request.method == "GET":
        return Response(SellerMeSerializer(profile, context={"request": request}).data)
    ser = SellerMeSerializer(profile, data=request.data, partial=True, context={"request": request})
    ser.is_valid(raise_exception=True)
    ser.save()
    return Response(SellerMeSerializer(profile, context={"request": request}).data)


@api_view(["POST", "DELETE"])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
@throttle_classes([UploadThrottle])
def avatar(request):
    """POST a photo (field 'avatar') to set it, DELETE to remove it. Photos are
    shrunk and their hidden location data removed."""
    profile = profile_for(request.user)
    if request.method == "DELETE":
        if profile.avatar:
            profile.avatar.delete(save=False)
        profile.avatar = None
        profile.save(update_fields=["avatar", "updated_at"])
        return Response(status=204)
    upload = request.FILES.get("avatar")
    if not upload:
        return Response({"avatar": ["Choose a photo."]}, status=400)
    try:
        main, _thumb = process_upload(upload)
    except ImageRejected as exc:
        return Response({"avatar": [str(exc)]}, status=400)
    if profile.avatar:
        profile.avatar.delete(save=False)
    profile.avatar.save(main.name, main, save=False)
    profile.save(update_fields=["avatar", "updated_at"])
    return Response(SellerMeSerializer(profile, context={"request": request}).data, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard(request):
    """Everything the seller dashboard overview needs in one call."""
    u = request.user
    personal = Listing.objects.filter(seller=u)
    everything = Listing.objects.filter(Q(seller=u) | Q(business_id__in=managed_business_ids(u)))
    now = timezone.now()

    def by_status(qs):
        out = {k: 0 for k, _ in Listing.STATUSES}
        for st in qs.values_list("status", flat=True):
            out[st] += 1
        return out

    from apps.inquiries.models import Inquiry
    from apps.notifications.models import Notification
    from apps.favourites.models import Favourite, SavedSearch
    from apps.businesses.models import Business, BusinessMembership, MembershipStatus
    selling_inq = Inquiry.objects.filter(listing__in=everything)
    member_rows = BusinessMembership.objects.filter(user=u, status=MembershipStatus.ACTIVE).select_related("business")
    businesses = {m.business_id: {"id": m.business_id, "name": m.business.name, "slug": m.business.slug,
                                  "status": m.business.status, "my_role": m.role} for m in member_rows}
    for b in Business.objects.filter(owner=u):
        businesses.setdefault(b.id, {"id": b.id, "name": b.name, "slug": b.slug, "status": b.status, "my_role": "owner"})
    profile = profile_for(u)
    missing = [label for ok, label in [
        (bool(u.phone_number), "phone number"), (bool(profile.avatar), "profile photo"),
        (bool(profile.location_district_id), "location"), (bool(profile.bio), "short description")] if not ok]
    return Response({
        "account": {"name": u.full_name, "account_type": u.account_type, "phone_verified": u.phone_verified,
                    "email_verified": u.email_verified, "is_active": u.is_active,
                    "profile_missing": missing},
        "my_listings": by_status(personal),
        "all_listings": by_status(everything),
        "live_listings": Listing.objects.live().filter(pk__in=everything.values("pk")).count(),
        "expiring_soon": everything.filter(status="published", expires_at__gt=now,
                                           expires_at__lte=now + timedelta(days=7)).count(),
        "total_views": everything.aggregate(v=Sum("views_count"))["v"] or 0,
        "inquiries": {"total": selling_inq.count(),
                      "unanswered": selling_inq.filter(status__in=["new", "read"]).count(),
                      "sent_as_buyer": Inquiry.objects.filter(buyer=u).count()},
        "unread_notifications": Notification.objects.filter(user=u, is_read=False).count(),
        "favourites": Favourite.objects.filter(user=u).count(),
        "saved_searches": SavedSearch.objects.filter(user=u).count(),
        "businesses": list(businesses.values()),
    })


@api_view(["GET"])
@permission_classes([AllowAny])
def public_profile(request, public_id):
    user = get_object_or_404(User, seller_handle__public_id=public_id, is_active=True)
    return Response(SellerPublicSerializer(profile_for(user), context={"request": request}).data)


@api_view(["GET"])
@permission_classes([AllowAny])
def public_listings(request, public_id):
    user = get_object_or_404(User, seller_handle__public_id=public_id, is_active=True)
    qs = (Listing.objects.live().filter(seller=user)
          .select_related("category", "district", "town", "locality", "seller", "business")
          .prefetch_related("photos").order_by("-is_featured", "-published_at")[:60])
    return Response(ListingCardSerializer(qs, many=True, context={"request": request}).data)
