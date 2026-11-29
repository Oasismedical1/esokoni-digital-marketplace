import re

from rest_framework import serializers

from apps.messaging.serializers import MessageSerializer

from .models import Inquiry

PHONE_RE = re.compile(r"^\+?[0-9 ()-]{9,20}$")


class InquiryCreateSerializer(serializers.Serializer):
    subject = serializers.CharField(max_length=150, required=False, allow_blank=True)
    message = serializers.CharField(max_length=2000)
    contact_preference = serializers.ChoiceField(choices=Inquiry.CONTACT_PREFERENCES, required=False, default="in_app")
    buyer_name = serializers.CharField(max_length=120, required=False, allow_blank=True)
    buyer_phone = serializers.CharField(max_length=30, required=False, allow_blank=True)
    buyer_email = serializers.EmailField(required=False, allow_blank=True)

    def validate_message(self, v):
        v = v.strip()
        if len(v) < 5:
            raise serializers.ValidationError("Write a short message to the seller.")
        return v

    def validate_buyer_phone(self, v):
        v = (v or "").strip()
        if v and not PHONE_RE.match(v):
            raise serializers.ValidationError("Enter a valid phone number.")
        return v

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.is_authenticated:
            if not attrs.get("buyer_name", "").strip():
                raise serializers.ValidationError({"buyer_name": "Your name is required."})
            if not (attrs.get("buyer_phone") or attrs.get("buyer_email")):
                raise serializers.ValidationError({"buyer_phone": "Give a phone number or email so the seller can reply."})
            if attrs.get("contact_preference") == "in_app":
                attrs["contact_preference"] = "phone" if attrs.get("buyer_phone") else "in_app"
        if attrs.get("contact_preference") in ("phone", "whatsapp"):
            phone = attrs.get("buyer_phone") or (user.phone_number if user.is_authenticated else "")
            if not phone:
                raise serializers.ValidationError({"buyer_phone": "Add your phone number to be called or WhatsApped."})
        return attrs


class InquirySerializer(serializers.ModelSerializer):
    listing = serializers.SerializerMethodField()
    role = serializers.SerializerMethodField()
    unread = serializers.SerializerMethodField()
    buyer_display = serializers.SerializerMethodField()
    contact = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    conversation_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = Inquiry
        fields = ["id", "listing", "role", "status", "status_display", "subject", "message", "contact_preference",
                  "buyer_display", "contact", "unread", "conversation_id", "seller_archived", "responded_at",
                  "last_message_at", "created_at"]

    def _role(self, obj):
        user = self.context["request"].user
        return "buyer" if obj.buyer_id == user.id else "seller"

    def get_role(self, obj):
        return self._role(obj)

    def get_listing(self, obj):
        l = obj.listing
        return {"public_reference": l.public_reference, "title": l.title, "price": l.price,
                "currency": l.currency, "status": l.status}

    def get_buyer_display(self, obj):
        if obj.buyer:
            return obj.buyer.full_name or obj.buyer.first_name
        return obj.buyer_name

    def get_contact(self, obj):
        # Only the seller side sees the buyer's phone/email.
        if self._role(obj) != "seller":
            return None
        if obj.buyer:
            return {"phone": obj.buyer_phone or obj.buyer.phone_number or None, "email": obj.buyer.email}
        return {"phone": obj.buyer_phone or None, "email": obj.buyer_email or None}

    def get_unread(self, obj):
        seen = obj.buyer_last_read_at if self._role(obj) == "buyer" else obj.seller_last_read_at
        return seen is None or obj.last_message_at > seen


class InquiryDetailSerializer(InquirySerializer):
    messages = serializers.SerializerMethodField()

    class Meta(InquirySerializer.Meta):
        fields = InquirySerializer.Meta.fields + ["messages"]

    def get_messages(self, obj):
        if not obj.conversation_id:
            return []
        qs = obj.conversation.messages.select_related("sender").prefetch_related("attachments")
        return MessageSerializer(qs, many=True, context=self.context).data


class ReplySerializer(serializers.Serializer):
    body = serializers.CharField(max_length=2000)

    def validate_body(self, v):
        v = v.strip()
        if not v:
            raise serializers.ValidationError("Message cannot be empty.")
        return v
