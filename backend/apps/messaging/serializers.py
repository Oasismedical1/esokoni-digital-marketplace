from rest_framework import serializers

from .models import Conversation, Message


def _abs(request, f):
    if not f:
        return None
    try:
        url = f.url
    except ValueError:
        return None
    return request.build_absolute_uri(url) if request else url


class MessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.SerializerMethodField()
    mine = serializers.SerializerMethodField()
    images = serializers.SerializerMethodField()
    order = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ["id", "body", "images", "sender_name", "mine", "created_at", "order"]

    def get_sender_name(self, obj):
        return obj.sender.first_name if obj.sender else "Deleted user"

    def get_mine(self, obj):
        req = self.context.get("request")
        return bool(req and obj.sender_id == req.user.id)

    def get_order(self, obj):
        """Stage 8D: the order card shown in the chat for an order step."""
        from django.core.exceptions import ObjectDoesNotExist
        try:
            ev = obj.order_event
        except (ObjectDoesNotExist, AttributeError):
            return None
        if ev is None:
            return None
        o = ev.order
        total = o.total
        return {"reference": o.reference, "kind": ev.kind, "status": o.status, "status_display": o.get_status_display(),
                "title": o.title, "quantity": o.quantity, "fulfilment": o.fulfilment, "currency": o.currency,
                "total": None if total is None else str(total)}

    def get_images(self, obj):
        req = self.context.get("request")
        return [_abs(req, a.image) for a in obj.attachments.all()]


class ConversationSerializer(serializers.ModelSerializer):
    listing = serializers.SerializerMethodField()
    other_party = serializers.SerializerMethodField()
    role = serializers.SerializerMethodField()
    unread = serializers.SerializerMethodField()
    archived = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = ["id", "subject", "listing", "role", "other_party", "unread", "archived", "last_message",
                  "last_message_at", "created_at"]

    def _me(self):
        return self.context["request"].user

    def _participant(self, obj):
        me = self._me()
        for p in obj.participants.all():
            if p.user_id == me.id:
                return p
        return None

    def get_role(self, obj):
        return "buyer" if obj.buyer_id == self._me().id else "seller"

    def get_listing(self, obj):
        l = obj.listing
        if not l:
            return None
        return {"public_reference": l.public_reference, "title": l.title, "price": l.price,
                "currency": l.currency, "status": l.status}

    def get_other_party(self, obj):
        if obj.buyer_id == self._me().id:
            if obj.business:
                return {"id": obj.seller_id, "name": obj.business.name, "business_id": obj.business_id}
            return {"id": obj.seller_id, "name": obj.seller.first_name}
        return {"id": obj.buyer_id, "name": obj.buyer.full_name or obj.buyer.first_name}

    def get_unread(self, obj):
        p = self._participant(obj)
        seen = p.last_read_at if p else None
        return bool(obj.last_message_at and (seen is None or obj.last_message_at > seen))

    def get_archived(self, obj):
        p = self._participant(obj)
        return bool(p and p.archived)

    def get_last_message(self, obj):
        m = obj.messages.order_by("-created_at", "-id").first()
        if not m:
            return None
        return {"body": (m.body or "[photo]")[:120], "mine": m.sender_id == self._me().id, "created_at": m.created_at}


class ConversationDetailSerializer(ConversationSerializer):
    messages = serializers.SerializerMethodField()

    class Meta(ConversationSerializer.Meta):
        fields = ConversationSerializer.Meta.fields + ["messages"]

    def get_messages(self, obj):
        qs = obj.messages.select_related("sender", "order_event__order").prefetch_related("attachments").order_by("-created_at", "-id")[:200]
        return MessageSerializer(list(reversed(list(qs))), many=True, context=self.context).data
