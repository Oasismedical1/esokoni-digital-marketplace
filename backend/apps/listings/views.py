import re
from datetime import timedelta
from urllib.parse import quote

from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated

from apps.security.permissions import IsAdminUser  # staff + two-factor (Stage 8B)
from rest_framework.response import Response

from apps.businesses.models import Business, BusinessMembership, MembershipRole, MembershipStatus
from apps.businesses.permissions import can_manage_listings
from apps.core.throttles import ContactRevealThrottle, UploadThrottle

from . import services
from .filters import apply_filters
from .images import ImageRejected, delete_files, process_upload
from .models import Listing, ListingImage


def _activity(listing, user, action, detail=""):
    if listing.business_id:
        from apps.businesses.models import log_activity
        log_activity(listing.business, user, action, detail or listing.title, listing=listing)
from .serializers import (
    ListingCardSerializer, ListingDetailSerializer, ListingImageSerializer, ListingWriteSerializer,
    ModerationListingSerializer, OwnerListingSerializer, PhotoUploadSerializer,
)

CARD_RELATED = ("category", "district", "town", "locality", "seller", "business")


def _action_error(exc):
    data = {"detail": str(exc)}
    if getattr(exc, "code", None):
        data["code"] = exc.code
        if exc.code == "limit_reached":
            data["upgrade"] = "/api/v1/billing/plans/"
    return Response(data, status=status.HTTP_400_BAD_REQUEST)


def whatsapp_number(raw):
    """0772123456 / +256 772 123456 -> 256772123456 (digits only, for wa.me)."""
    digits = re.sub(r"\D", "", raw or "")
    if digits.startswith("0") and len(digits) == 10:
        digits = "256" + digits[1:]
    return digits


# ---------------- public ----------------

class PublicListingViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /listings/?q=&category=&district=... and GET /listings/<reference>/"""
    permission_classes = [AllowAny]
    lookup_field = "public_reference"

    def get_queryset(self):
        qs = Listing.objects.live().select_related(*CARD_RELATED, "seller__esokoni_profile").prefetch_related("photos")
        if self.action == "list":
            return apply_filters(qs, self.request.query_params)
        return qs.prefetch_related("field_values")

    def get_serializer_class(self):
        return ListingDetailSerializer if self.action == "retrieve" else ListingCardSerializer

    def retrieve(self, request, *args, **kwargs):
        listing = self.get_object()
        if not (request.user.is_authenticated and request.user.id == listing.seller_id):
            Listing.objects.filter(pk=listing.pk).update(views_count=F("views_count") + 1)
            _insight(listing.pk, "views")  # Stage 8C: daily numbers for the seller
        from apps.buyers.models import record_view
        record_view(request.user, listing)
        data = self.get_serializer(listing).data
        if request.user.is_authenticated:
            from apps.favourites.models import Favourite
            data["saved"] = Favourite.objects.filter(user=request.user, listing=listing).exists()
        return Response(data)

    @action(detail=True, methods=["get"])
    def related(self, request, public_reference=None):
        """Similar adverts: same category; scored by matching details (make, model...),
        similar price, same district and same business."""
        from .recommend import similar_listings
        listing = self.get_object()
        items = similar_listings(listing, limit=8)
        return Response(ListingCardSerializer(items, many=True, context={"request": request}).data)

    @action(detail=True, methods=["get"])
    def share(self, request, public_reference=None):
        listing = self.get_object()
        from django.conf import settings as dj_settings
        site = getattr(dj_settings, "ESOKONI_SITE_URL", "").rstrip("/") or request.build_absolute_uri("/").rstrip("/")
        url = f"{site}/listings/{listing.public_reference}"
        text = f"{listing.title} - {listing.price_label} on ESOKONI"
        return Response({
            "url": url, "text": text,
            "whatsapp": f"https://wa.me/?text={quote(text + ' ' + url)}",
            "facebook": f"https://www.facebook.com/sharer/sharer.php?u={quote(url)}",
            "x": f"https://twitter.com/intent/tweet?text={quote(text)}&url={quote(url)}",
            "email": f"mailto:?subject={quote(listing.title)}&body={quote(text + ' ' + url)}",
        })

    @action(detail=True, methods=["get"], permission_classes=[IsAuthenticated], throttle_classes=[ContactRevealThrottle])
    def contact(self, request, public_reference=None):
        """Phone and WhatsApp are shown only to signed-in users, to stop scraping."""
        listing = self.get_object()
        if request.user.id != listing.seller_id:
            _insight(listing.pk, "contact_reveals")  # Stage 8C
        tip = "Meet in a public place, inspect before paying, and never send money in advance."
        if listing.business:
            phone = listing.business.phone or listing.seller.phone_number
            wa_raw = listing.business.whatsapp or phone
        else:
            profile = getattr(listing.seller, "esokoni_profile", None)
            pref = profile.preferred_contact if profile else "phone_whatsapp"
            if pref == "in_app":
                return Response({"phone": None, "whatsapp": None, "whatsapp_url": None, "in_app_only": True,
                                 "message": "This seller prefers messages on ESOKONI. Send an inquiry.",
                                 "safety_tip": tip})
            phone = listing.seller.phone_number
            wa_raw = (profile.whatsapp_number if profile and profile.whatsapp_number else "") or phone
            if pref == "phone":
                wa_raw = ""
            elif pref == "whatsapp":
                phone = ""
        wa = whatsapp_number(wa_raw)
        text = quote(f"Hello, I saw your advert on ESOKONI: {listing.title} ({listing.public_reference}). Is it still available?")
        return Response({
            "in_app_only": False,
            "phone": phone or None,
            "whatsapp": wa or None,
            "whatsapp_url": f"https://wa.me/{wa}?text={text}" if wa else None,
            "safety_tip": tip,
        })


# ---------------- seller ----------------

def _insight(listing_id, metric):
    """Stage 8C advert statistics; never allowed to break the page."""
    try:
        from apps.insights.services import bump
        bump(listing_id, metric)
    except Exception:
        pass


def managed_business_ids(user):
    """Businesses whose ads this user may manage: owner, or an active owner/admin/
    manager/listing-manager member."""
    ids = set(BusinessMembership.objects.filter(
        user=user, status=MembershipStatus.ACTIVE,
        role__in=[MembershipRole.OWNER, MembershipRole.ADMIN, MembershipRole.MANAGER, MembershipRole.LISTING_MANAGER],
    ).values_list("business_id", flat=True))
    ids.update(Business.objects.filter(owner=user).values_list("id", flat=True))
    return list(ids)


class MyListingViewSet(viewsets.ModelViewSet):
    """Seller portal: /my/listings/ (own ads plus ads of businesses the user manages)."""
    permission_classes = [IsAuthenticated]
    lookup_field = "public_reference"
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        u = self.request.user
        qs = (Listing.objects.filter(Q(seller=u) | Q(business_id__in=managed_business_ids(u)))
              .select_related(*CARD_RELATED).prefetch_related("photos", "field_values__field"))
        st = self.request.query_params.get("status")
        now = timezone.now()
        if st == "expiring":
            qs = qs.filter(status="published", expires_at__lte=now + timedelta(days=7), expires_at__gt=now)
        elif st:
            qs = qs.filter(status=st)
        business = self.request.query_params.get("business")
        if business and str(business).isdigit():
            qs = qs.filter(business_id=int(business))
        return qs.order_by("-updated_at")

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return ListingWriteSerializer
        return OwnerListingSerializer

    def _check_can_edit(self, listing):
        u = self.request.user
        if listing.seller_id == u.id:
            return
        if listing.business and (listing.business.owner_id == u.id or can_manage_listings(listing.business, u)):
            return
        raise PermissionDenied("You cannot change this listing.")

    def create(self, request, *args, **kwargs):
        ser = ListingWriteSerializer(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        listing = ser.save()
        _activity(listing, request.user, "listing_created")
        return Response(OwnerListingSerializer(listing, context={"request": request}).data, status=201)

    def update(self, request, *args, **kwargs):
        listing = self.get_object()
        self._check_can_edit(listing)
        if listing.status in ("suspended", "sold", "archived"):
            return Response({"detail": f"A {listing.get_status_display().lower()} listing cannot be edited."}, status=400)
        ser = ListingWriteSerializer(listing, data=request.data, partial=kwargs.get("partial", False),
                                     context={"request": request})
        ser.is_valid(raise_exception=True)
        listing = ser.save()
        changed = getattr(listing, "_changed_fields", [])
        old_price = getattr(listing, "_old_price", None)
        services.after_edit(listing, changed, request.user)
        if "price" in changed and listing.status == "published" and old_price is not None and listing.price is not None:
            services.notify_savers(listing, "Price change on a saved advert",
                                   f"'{listing.title}' is now {listing.price_label} (was {listing.currency} {old_price:,.0f}).")
        if changed:
            _activity(listing, request.user, "listing_edited", "Changed: " + ", ".join(changed))
        listing.refresh_from_db()
        return Response(OwnerListingSerializer(listing, context={"request": request}).data)

    def destroy(self, request, *args, **kwargs):
        listing = self.get_object()
        self._check_can_edit(listing)
        if listing.status not in ("draft", "rejected"):
            return Response({"detail": "Only drafts and rejected ads can be deleted. Archive it instead."}, status=400)
        for p in listing.photos.all():
            delete_files(p)
        _activity(listing, request.user, "listing_deleted")
        listing.delete()
        return Response(status=204)

    def _run(self, request, fn, *args):
        listing = self.get_object()
        self._check_can_edit(listing)
        try:
            listing = fn(listing, request.user, *args)
        except services.ListingActionError as exc:
            return _action_error(exc)
        _activity(listing, request.user, f"listing_{fn.__name__}")
        return Response(OwnerListingSerializer(listing, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def submit(self, request, public_reference=None):
        return self._run(request, services.submit)

    @action(detail=True, methods=["post"], url_path="mark-sold")
    def mark_sold(self, request, public_reference=None):
        return self._run(request, services.mark_sold)

    @action(detail=True, methods=["post"])
    def renew(self, request, public_reference=None):
        return self._run(request, services.renew)

    @action(detail=True, methods=["post"])
    def unpublish(self, request, public_reference=None):
        return self._run(request, services.unpublish)

    @action(detail=True, methods=["post"])
    def archive(self, request, public_reference=None):
        return self._run(request, services.archive)

    @action(detail=True, methods=["get", "post"], parser_classes=[MultiPartParser, FormParser],
            throttle_classes=[UploadThrottle])
    def photos(self, request, public_reference=None):
        listing = self.get_object()
        if request.method == "GET":
            return Response(ListingImageSerializer(listing.photos.all(), many=True, context={"request": request}).data)
        self._check_can_edit(listing)
        if listing.status in ("suspended", "sold", "archived"):
            return Response({"detail": "Photos cannot be added to this listing."}, status=400)
        limit = services.max_photos(listing)
        if listing.photos.count() >= limit:
            return Response({"detail": f"Your package allows {limit} photos per advert.", "code": "photo_limit",
                             "upgrade": "/api/v1/billing/plans/"}, status=400)
        ser = PhotoUploadSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            main, thumb = process_upload(ser.validated_data["image"])
        except ImageRejected as exc:
            return Response({"image": [str(exc)]}, status=400)
        first = not listing.photos.exists()
        photo = ListingImage(listing=listing, caption=ser.validated_data.get("caption", ""),
                             is_primary=first or ser.validated_data.get("is_primary", False),
                             sort_order=listing.photos.count())
        photo.image.save(main.name, main, save=False)
        photo.thumbnail.save(thumb.name, thumb, save=False)
        photo.save()
        from .images import photo_hash
        photo.phash = photo_hash(photo.image)
        if photo.phash:
            photo.save(update_fields=["phash"])
        if listing.status == "published":
            services.after_edit(listing, ["description"], request.user)  # new photo -> quick re-check
        return Response(ListingImageSerializer(photo, context={"request": request}).data, status=201)

    @action(detail=True, methods=["delete"], url_path=r"photos/(?P<photo_id>\d+)")
    def delete_photo(self, request, public_reference=None, photo_id=None):
        listing = self.get_object()
        self._check_can_edit(listing)
        photo = get_object_or_404(ListingImage, pk=photo_id, listing=listing)
        if listing.status in ("published", "pending") and listing.photos.count() <= services.min_photos():
            return Response({"detail": "A live listing must keep at least one photo."}, status=400)
        was_primary = photo.is_primary
        delete_files(photo)
        photo.delete()
        if was_primary:
            nxt = listing.photos.first()
            if nxt:
                nxt.is_primary = True
                nxt.save()
        return Response(status=204)

    @action(detail=True, methods=["post"], url_path=r"photos/(?P<photo_id>\d+)/primary")
    def primary_photo(self, request, public_reference=None, photo_id=None):
        listing = self.get_object()
        self._check_can_edit(listing)
        photo = get_object_or_404(ListingImage, pk=photo_id, listing=listing)
        photo.is_primary = True
        photo.save()
        return Response(ListingImageSerializer(listing.photos.all(), many=True, context={"request": request}).data)

    @action(detail=False, methods=["get"])
    def summary(self, request):
        """Numbers for the seller dashboard."""
        u = request.user
        qs = Listing.objects.filter(Q(seller=u) | Q(business_id__in=managed_business_ids(u)))
        counts = dict(qs.order_by().values_list("status").annotate(n=Count("id")).values_list("status", "n"))
        now = timezone.now()
        expiring = qs.filter(status="published", expires_at__gt=now, expires_at__lte=now + timedelta(days=7)).count()
        views = qs.aggregate(v=Sum("views_count"))["v"] or 0
        inquiries = 0
        try:
            from apps.inquiries.models import Inquiry
            inquiries = Inquiry.objects.filter(listing__in=qs).count()
            new_inquiries = Inquiry.objects.filter(listing__in=qs, status="new").count()
        except Exception:  # inquiries app not installed
            new_inquiries = 0
        return Response({
            "by_status": {k: counts.get(k, 0) for k, _ in Listing.STATUSES},
            "total": sum(counts.values()),
            "expiring_soon": expiring,
            "total_views": views,
            "inquiries": inquiries,
            "new_inquiries": new_inquiries,
        })


# ---------------- moderation (staff) ----------------

class ModerationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Staff queue: GET /moderation/listings/?status=pending, then approve/reject/suspend.
    (The fuller Stage 7 queue is at /admin/listings/.)"""
    from apps.administration.permissions import AdminPermission as _AP
    permission_classes = [_AP]
    admin_permissions = {"list": "listings.view", "retrieve": "listings.view", "*": "listings.moderate"}
    lookup_field = "public_reference"
    serializer_class = ModerationListingSerializer

    def get_queryset(self):
        qs = (Listing.objects.select_related(*CARD_RELATED)
              .prefetch_related("photos", "field_values__field", "moderation_logs__actor"))
        st = self.request.query_params.get("status", "pending")
        if st != "all":
            qs = qs.filter(status=st)
        return qs.order_by("submitted_at", "created_at") if st == "pending" else qs.order_by("-updated_at")

    def _decide(self, request, fn, needs_reason=False):
        listing = self.get_object()
        reason = (request.data.get("reason") or "").strip()
        old_status = listing.status
        try:
            listing = fn(listing, request.user, reason) if needs_reason or reason else fn(listing, request.user)
        except services.ListingActionError as exc:
            return _action_error(exc)
        from apps.administration.services import audit
        audit.record(request, f"listing.{fn.__name__}", ("listing", listing.public_reference, listing.title),
                     before={"status": old_status}, after={"status": listing.status}, reason=reason)
        return Response(ModerationListingSerializer(listing, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, public_reference=None):
        return self._decide(request, services.approve)

    @action(detail=True, methods=["post"])
    def reject(self, request, public_reference=None):
        return self._decide(request, services.reject, needs_reason=True)

    @action(detail=True, methods=["post"])
    def suspend(self, request, public_reference=None):
        return self._decide(request, services.suspend, needs_reason=True)
