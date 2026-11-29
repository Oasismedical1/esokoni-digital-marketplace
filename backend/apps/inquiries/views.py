from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.buyers.models import is_blocked
from apps.core.throttles import InquiryThrottle
from apps.listings.models import Listing
from apps.listings.views import managed_business_ids
from apps.messaging import services as messaging
from apps.notifications.services import notify

from .models import Inquiry
from .serializers import InquiryCreateSerializer, InquiryDetailSerializer, InquirySerializer, ReplySerializer


def _first_response(inquiry, when):
    if inquiry.responded_at is None:
        inquiry.responded_at = when


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([InquiryThrottle])
def create_inquiry(request, public_reference):
    """POST /listings/<reference>/inquire/  (guests allowed).
    The enquiry records the buyer's interest. For signed-in buyers it also opens
    (or continues) the conversation with the seller."""
    listing = get_object_or_404(Listing.objects.live(), public_reference=public_reference)
    user = request.user if request.user.is_authenticated else None
    if user and user.id == listing.seller_id:
        return Response({"detail": "You cannot send an enquiry on your own advertisement."}, status=400)
    if user:
        from apps.administration.services.accounts import is_restricted
        if is_restricted(user):
            return Response({"detail": "Your account is restricted, so you cannot send enquiries right now."}, status=400)
    if user and is_blocked(user, listing.seller):
        return Response({"detail": "You cannot contact this seller."}, status=400)
    ser = InquiryCreateSerializer(data=request.data, context={"request": request})
    ser.is_valid(raise_exception=True)
    d = ser.validated_data
    subject = (d.get("subject") or f"Enquiry about {listing.title}")[:150]

    conv = None
    if user:
        existing = Inquiry.objects.filter(listing=listing, buyer=user).exclude(status__in=["closed", "spam"]).first()
        try:
            conv, _ = messaging.start_conversation(user, listing)
            # a brand-new enquiry is announced as "new enquiry" below, not as a chat message
            messaging.send_message(conv, user, d["message"], quiet=existing is None)
        except messaging.MessagingError as exc:
            return Response({"detail": str(exc)}, status=400)
        if existing:  # one open enquiry per buyer per advert; new text goes to the conversation
            existing.last_message_at = timezone.now()
            existing.buyer_last_read_at = existing.last_message_at
            existing.conversation = conv
            existing.seller_archived = False
            existing.save(update_fields=["last_message_at", "buyer_last_read_at", "conversation", "seller_archived"])
            return Response(InquiryDetailSerializer(existing, context={"request": request}).data, status=200)

    inquiry = Inquiry.objects.create(
        listing=listing, buyer=user, subject=subject, message=d["message"], conversation=conv,
        contact_preference=d.get("contact_preference") or "in_app",
        buyer_name=(d.get("buyer_name") or (user.full_name if user else "")).strip(),
        buyer_phone=d.get("buyer_phone") or (user.phone_number if user else ""),
        buyer_email=d.get("buyer_email") or (user.email if user else ""),
    )
    if user:
        inquiry.buyer_last_read_at = inquiry.last_message_at
        inquiry.save(update_fields=["buyer_last_read_at"])
    notify(listing.seller, "new_inquiry", f"New enquiry about {listing.title}", d["message"][:200],
           f"/my/inquiries/{inquiry.id}")
    if user:
        return Response(InquiryDetailSerializer(inquiry, context={"request": request}).data, status=201)
    return Response({"detail": "Your message was sent to the seller.", "id": inquiry.id}, status=201)


class InquiryViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """GET /inquiries/?role=buying|selling&status=new&archived=1"""
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        u = self.request.user
        selling = Q(listing__seller=u) | Q(listing__business_id__in=managed_business_ids(u))
        role = self.request.query_params.get("role")
        if role == "buying":
            qs = Inquiry.objects.filter(buyer=u)
        elif role == "selling":
            qs = Inquiry.objects.filter(selling)
        else:
            qs = Inquiry.objects.filter(Q(buyer=u) | selling)
        if self.action == "list":
            st = self.request.query_params.get("status")
            if st:
                qs = qs.filter(status=st)
            elif role != "buying":
                qs = qs.exclude(Q(status="spam") & ~Q(buyer=u))
            if role == "selling":
                archived = self.request.query_params.get("archived") in ("1", "true", "yes")
                qs = qs.filter(seller_archived=archived)
        return qs.select_related("listing", "buyer", "conversation").distinct()

    def get_serializer_class(self):
        return InquiryDetailSerializer if self.action == "retrieve" else InquirySerializer

    def _is_seller_side(self, inquiry):
        return inquiry.buyer_id != self.request.user.id

    def retrieve(self, request, *args, **kwargs):
        inquiry = self.get_object()
        now = timezone.now()
        if self._is_seller_side(inquiry):
            inquiry.seller_last_read_at = now
            if inquiry.status == "new":
                inquiry.status = "read"
            inquiry.save(update_fields=["seller_last_read_at", "status"])
        else:
            inquiry.buyer_last_read_at = now
            inquiry.save(update_fields=["buyer_last_read_at"])
        return Response(InquiryDetailSerializer(inquiry, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def messages(self, request, pk=None):
        """Reply. Signed-in buyers: goes into the conversation. Guests: recorded as
        responded and the buyer's contact details are returned."""
        inquiry = self.get_object()
        if inquiry.status in ("closed", "spam"):
            return Response({"detail": "This enquiry is closed."}, status=400)
        ser = ReplySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        seller_side = self._is_seller_side(inquiry)
        now = timezone.now()
        if inquiry.conversation_id:
            try:
                messaging.send_message(inquiry.conversation, request.user, ser.validated_data["body"])
            except messaging.MessagingError as exc:
                return Response({"detail": str(exc)}, status=400)
        inquiry.last_message_at = now
        fields = ["last_message_at"]
        if seller_side:
            inquiry.seller_last_read_at = now
            inquiry.status = "replied"
            _first_response(inquiry, now)
            fields += ["seller_last_read_at", "status", "responded_at"]
        else:
            inquiry.buyer_last_read_at = now
            fields += ["buyer_last_read_at"]
        inquiry.save(update_fields=fields)
        if seller_side and inquiry.buyer_id is None:
            return Response({"detail": "Saved. This buyer is not signed in: contact them by phone or email.",
                             "contact": {"phone": inquiry.buyer_phone or None, "email": inquiry.buyer_email or None}},
                            status=201)
        inquiry.refresh_from_db()
        return Response(InquiryDetailSerializer(inquiry, context={"request": request}).data, status=201)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        """Mark resolved."""
        inquiry = self.get_object()
        inquiry.status = "closed"
        if self._is_seller_side(inquiry):
            _first_response(inquiry, timezone.now())
        inquiry.save(update_fields=["status", "responded_at"])
        if self._is_seller_side(inquiry) and inquiry.buyer:
            notify(inquiry.buyer, "inquiry_reply", f"Enquiry closed: {inquiry.listing.title}",
                   "The seller marked your enquiry as resolved.", f"/my/inquiries/{inquiry.id}")
        return Response({"status": inquiry.status})

    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        inquiry = self.get_object()
        if not self._is_seller_side(inquiry):
            return Response({"detail": "Only the seller can archive an enquiry."}, status=403)
        inquiry.seller_archived = request.data.get("archived", True) not in (False, "false", "0", 0)
        inquiry.save(update_fields=["seller_archived"])
        return Response({"seller_archived": inquiry.seller_archived})

    @action(detail=True, methods=["post"])
    def spam(self, request, pk=None):
        inquiry = self.get_object()
        if not self._is_seller_side(inquiry):
            return Response({"detail": "Only the seller can mark an enquiry as spam."}, status=403)
        inquiry.status = "spam"
        inquiry.save(update_fields=["status"])
        return Response({"status": inquiry.status})
