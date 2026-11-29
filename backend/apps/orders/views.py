from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import mixins, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.listings.models import Listing
from apps.locations.models import District

from . import services
from .models import Order, SellerReview
from .serializers import OrderDetailSerializer, OrderSerializer, OrderSettingsSerializer


class OrderViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """GET /orders/?role=buyer|seller&status=open|closed|<status>   GET /orders/<ORD-...>/
    POST /orders/ {listing, quantity, fulfilment, phone, district, address, note}
    POST /orders/<ref>/accept|decline|ready|delivered|complete|cancel|review/   GET /orders/summary/"""
    permission_classes = [IsAuthenticated]
    lookup_field = "reference"
    lookup_value_regex = "ORD-[A-Z0-9]{6}"

    def get_queryset(self):
        u = self.request.user
        seller_q = Q(seller=u) | Q(business_id__in=services.managed_ids(u))
        role = self.request.query_params.get("role")
        if role == "buyer":
            qs = Order.objects.filter(buyer=u)
        elif role == "seller":
            qs = Order.objects.filter(seller_q)
        else:
            qs = Order.objects.filter(Q(buyer=u) | seller_q)
        st = self.request.query_params.get("status")
        if st == "open":
            qs = qs.filter(status__in=Order.OPEN)
        elif st == "closed":
            qs = qs.exclude(status__in=Order.OPEN)
        elif st in dict(Order.STATUSES):
            qs = qs.filter(status=st)
        return (qs.select_related("listing", "business", "buyer", "seller", "district")
                .prefetch_related("listing__photos", "events__actor").distinct().order_by("-created_at", "-id"))

    def get_serializer_class(self):
        return OrderDetailSerializer if self.action == "retrieve" else OrderSerializer

    def _detail(self, order, code=200):
        order = self.get_queryset().get(pk=order.pk)
        return Response(OrderDetailSerializer(order, context={"request": self.request}).data, status=code)

    def create(self, request):
        d = request.data
        listing = get_object_or_404(Listing.objects.live().select_related("seller", "business"),
                                    public_reference=str(d.get("listing") or "").strip())
        district = None
        if d.get("district"):
            district = District.objects.filter(pk=d.get("district")).first()
        try:
            order = services.place_order(request.user, listing, quantity=d.get("quantity", 1),
                                         fulfilment=str(d.get("fulfilment") or "pickup"), phone=d.get("phone"),
                                         district=district, address=d.get("address", ""), note=d.get("note", ""))
        except services.OrderError as exc:
            return Response({"detail": str(exc)}, status=400)
        return self._detail(order, 201)

    def _run(self, fn, *args):
        order = self.get_object()
        try:
            order = fn(order, self.request.user, *args)
        except services.OrderError as exc:
            return Response({"detail": str(exc)}, status=400)
        return self._detail(order)

    @action(detail=True, methods=["post"])
    def accept(self, request, reference=None):
        return self._run(services.accept)

    @action(detail=True, methods=["post"])
    def decline(self, request, reference=None):
        return self._run(services.decline, request.data.get("reason", ""))

    @action(detail=True, methods=["post"])
    def ready(self, request, reference=None):
        return self._run(services.mark_ready)

    @action(detail=True, methods=["post"])
    def delivered(self, request, reference=None):
        return self._run(services.mark_delivered)

    @action(detail=True, methods=["post"])
    def complete(self, request, reference=None):
        return self._run(services.complete)

    @action(detail=True, methods=["post"])
    def cancel(self, request, reference=None):
        return self._run(services.cancel, request.data.get("reason", ""))

    @action(detail=True, methods=["post"])
    def review(self, request, reference=None):
        order = self.get_object()
        try:
            services.review(order, request.user, request.data.get("rating"), request.data.get("comment", ""))
        except services.OrderError as exc:
            return Response({"detail": str(exc)}, status=400)
        return self._detail(order)

    @action(detail=False, methods=["get"])
    def summary(self, request):
        return Response(services.summary(request.user))


@api_view(["GET", "PUT", "PATCH"])
@permission_classes([IsAuthenticated])
def order_settings(request, ref):
    """The seller switches online orders on for an advert and sets stock, pickup and delivery."""
    listing = get_object_or_404(Listing, public_reference=ref)
    if not services.can_manage(request.user, listing.seller_id, listing.business_id):
        return Response({"detail": "Not found."}, status=404)
    current = services.settings_for(listing)
    if request.method == "GET":
        data = OrderSettingsSerializer(current).data
        data["in_stock"] = listing.quantity
        data["orderable"] = listing.listing_type in services.ORDERABLE_TYPES
        return Response(data)
    ser = OrderSettingsSerializer(current, data=request.data, partial=request.method == "PATCH",
                                  context={"listing": listing})
    ser.is_valid(raise_exception=True)
    stock = ser.validated_data.pop("in_stock", None)
    obj = ser.save(listing=listing)
    if stock is not None and stock != listing.quantity:
        listing.quantity = stock
        listing.save(update_fields=["quantity", "updated_at"])
    data = OrderSettingsSerializer(obj).data
    data["in_stock"] = listing.quantity
    data["orderable"] = listing.listing_type in services.ORDERABLE_TYPES
    return Response(data)


@api_view(["GET"])
@permission_classes([AllowAny])
def seller_reviews(request, public_id):
    user = get_object_or_404(get_user_model(), seller_handle__public_id=public_id, is_active=True)
    rows = SellerReview.objects.filter(seller=user, is_hidden=False).select_related("buyer")[:20]
    return Response({
        "rating": services.rating_for(user),
        "reviews": [{"rating": r.rating, "comment": r.comment, "created_at": r.created_at,
                     "buyer": f"{r.buyer.first_name} {(r.buyer.last_name or '')[:1]}".strip() or "Buyer"} for r in rows],
    })
