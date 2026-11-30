from rest_framework import serializers

from . import services
from .models import Order, OrderEvent, OrderSettings, SellerReview


def _photo(request, listing):
    if not listing:
        return None
    photos = list(listing.photos.all())
    p = next((x for x in photos if x.is_primary), photos[0] if photos else None)
    if not p:
        return None
    f = p.thumbnail or p.image
    try:
        url = f.url
    except ValueError:
        return None
    return request.build_absolute_uri(url) if request else url


def _dec(v):
    return None if v is None else str(v)


class OrderEventSerializer(serializers.ModelSerializer):
    label = serializers.CharField(source="get_kind_display", read_only=True)
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = OrderEvent
        fields = ["kind", "label", "note", "actor_name", "created_at"]

    def get_actor_name(self, obj):
        return obj.actor.first_name if obj.actor else "ESOKONI"


class OrderSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    fulfilment_display = serializers.CharField(source="get_fulfilment_display", read_only=True)
    listing = serializers.SerializerMethodField()
    district = serializers.SerializerMethodField()
    unit_price = serializers.SerializerMethodField()
    delivery_fee = serializers.SerializerMethodField()
    subtotal = serializers.SerializerMethodField()
    total = serializers.SerializerMethodField()
    role = serializers.SerializerMethodField()
    other_party = serializers.SerializerMethodField()
    actions = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = ["reference", "status", "status_display", "listing", "title", "unit_price", "currency", "quantity",
                  "fulfilment", "fulfilment_display", "delivery_fee", "subtotal", "total", "district", "address",
                  "phone", "note", "decline_reason", "cancel_reason", "role", "other_party", "conversation",
                  "actions", "created_at", "accepted_at", "ready_at", "delivered_at", "completed_at", "closed_at"]

    def _user(self):
        return self.context["request"].user

    def get_listing(self, obj):
        l = obj.listing
        if not l:
            return None
        return {"public_reference": l.public_reference, "title": l.title, "status": l.status,
                "photo": _photo(self.context.get("request"), l)}

    def get_district(self, obj):
        return {"id": obj.district_id, "name": obj.district.name} if obj.district else None

    def get_unit_price(self, obj):
        return _dec(obj.unit_price)

    def get_delivery_fee(self, obj):
        return _dec(obj.delivery_fee)

    def get_subtotal(self, obj):
        return _dec(obj.subtotal)

    def get_total(self, obj):
        return _dec(obj.total)

    def get_role(self, obj):
        return "buyer" if obj.buyer_id == self._user().id else "seller"

    def get_other_party(self, obj):
        if obj.buyer_id == self._user().id:
            name = obj.business.name if obj.business else obj.seller.first_name
            return {"name": name or "Seller"}
        return {"name": obj.buyer.full_name or obj.buyer.first_name or "Buyer"}

    def get_actions(self, obj):
        return services.allowed_actions(obj, self._user())


class OrderDetailSerializer(OrderSerializer):
    events = OrderEventSerializer(many=True, read_only=True)
    review = serializers.SerializerMethodField()

    class Meta(OrderSerializer.Meta):
        fields = OrderSerializer.Meta.fields + ["events", "review"]

    def get_review(self, obj):
        try:
            r = obj.review
        except SellerReview.DoesNotExist:
            r = None
        return {"rating": r.rating, "comment": r.comment, "created_at": r.created_at} if r else None


class OrderSettingsSerializer(serializers.ModelSerializer):
    in_stock = serializers.IntegerField(min_value=0, max_value=100000, required=False, write_only=True)

    class Meta:
        model = OrderSettings
        fields = ["accepts_orders", "pickup", "delivery", "delivery_fee", "delivery_areas", "max_per_order", "in_stock"]
        extra_kwargs = {"delivery_fee": {"min_value": 0}}

    def validate(self, attrs):
        inst = self.instance
        get = lambda k: attrs.get(k, getattr(inst, k) if inst else None)  # noqa: E731
        listing = self.context["listing"]
        if get("accepts_orders"):
            if not services.orderable(listing):
                raise serializers.ValidationError({"accepts_orders": "Online orders are for goods for sale - not for "
                                                   "property, vehicles, jobs, services or rentals."})
            if not (get("pickup") or get("delivery")):
                raise serializers.ValidationError({"pickup": "Offer pickup, delivery or both."})
        return attrs
