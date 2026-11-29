from rest_framework import serializers

from apps.favourites.models import SavedSearch
from apps.notifications.models import Notification

from . import catalog
from .models import (CommunicationConsent, DeviceToken, MessageLog, MessageTemplate, NotificationDelivery,
                     ProviderConfiguration)


def _target(link):
    """'/listings/ESK-ABC123' -> {"type": "listing", "id": "ESK-ABC123"} so the app can open the right screen."""
    parts = [p for p in str(link or "").split("/") if p]
    if len(parts) < 2:
        return None
    names = {"listings": "listing", "billing": "billing", "conversations": "conversation", "messages": "conversation",
             "businesses": "business", "saved-searches": "saved_search", "support": "case", "reports": "report",
             "inquiries": "inquiry", "admin": "admin"}
    kind = names.get(parts[0])
    if not kind:
        return None
    return {"type": kind, "id": parts[-1]}


class NotificationItemSerializer(serializers.ModelSerializer):
    category = serializers.SerializerMethodField()
    category_label = serializers.SerializerMethodField()
    target = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ["id", "kind", "category", "category_label", "title", "body", "link", "target", "is_read", "read_at",
                  "is_archived", "created_at"]
        read_only_fields = fields

    def get_category(self, obj):
        return catalog.category_of(obj.kind)

    def get_category_label(self, obj):
        return catalog.CATEGORIES.get(catalog.category_of(obj.kind), ("Other notices",))[0]

    def get_target(self, obj):
        return _target(obj.link)


class DeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeviceToken
        fields = ["id", "token", "platform", "device_id", "app_version", "is_active", "created_at", "last_seen_at"]
        read_only_fields = ["id", "is_active", "created_at", "last_seen_at"]
        extra_kwargs = {"token": {"validators": []}}


class ConsentSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommunicationConsent
        fields = ["id", "channel", "purpose", "granted", "source", "created_at"]


class SavedSearchAlertSerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedSearch
        fields = ["id", "name", "params", "alerts_enabled", "frequency", "channels", "last_checked_at"]
        read_only_fields = ["id", "name", "params", "last_checked_at"]

    def validate_channels(self, value):
        allowed = {"email", "push"}  # what catalog offers for saved searches besides in-app
        if not isinstance(value, list) or any(v not in allowed for v in value):
            raise serializers.ValidationError("Choose from: email, push (in-app is always on).")
        return sorted(set(value))


class DeliverySerializer(serializers.ModelSerializer):
    event_type = serializers.CharField(source="event.event_type", read_only=True)
    user_email = serializers.SerializerMethodField()
    notification_title = serializers.CharField(source="notification.title", read_only=True, default="")

    class Meta:
        model = NotificationDelivery
        fields = ["id", "event_type", "user", "user_email", "notification", "notification_title", "channel",
                  "provider", "destination", "status", "attempts", "max_attempts", "next_attempt_at",
                  "provider_message_id", "last_error", "sent_at", "delivered_at", "created_at"]

    def get_user_email(self, obj):
        from .providers.base import mask
        return mask(obj.user.email)


class MessageLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = MessageLog
        fields = ["id", "delivery", "channel", "provider", "direction", "ok", "status", "http_status",
                  "provider_message_id", "summary", "created_at"]


class TemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = MessageTemplate
        fields = ["id", "event", "channel", "language", "subject", "body", "html", "whatsapp_template",
                  "whatsapp_params", "is_active", "updated_at"]
        read_only_fields = ["id", "updated_at"]

    def validate(self, attrs):
        channel = attrs.get("channel", getattr(self.instance, "channel", ""))
        if channel == "in_app":
            raise serializers.ValidationError({"channel": "In-app wording is set in Notification templates (Stage 7)."})
        if channel == "whatsapp" and not attrs.get("whatsapp_template", getattr(self.instance, "whatsapp_template", "")):
            raise serializers.ValidationError({"whatsapp_template": "Give the name of the template approved by Meta."})
        if channel == "sms" and len(attrs.get("body", getattr(self.instance, "body", "")) or "") > 459:
            raise serializers.ValidationError({"body": "SMS text must be at most 459 characters (3 SMS)."})
        return attrs


class ProviderConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProviderConfiguration
        fields = ["channel", "provider", "is_enabled", "sender_id", "options", "updated_at"]
        read_only_fields = ["channel", "updated_at"]

    def validate_options(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("Options must be an object.")
        secret_words = ("key", "secret", "token", "password")
        if any(any(w in str(k).lower() for w in secret_words) for k in value):
            raise serializers.ValidationError("Keep keys, tokens and passwords in the .env file, not here.")
        return value
