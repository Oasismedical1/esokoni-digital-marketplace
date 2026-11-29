from django.contrib import admin

from .models import (CommunicationConsent, CommunicationPreference, DeviceToken, MessageLog, MessageTemplate,
                     NotificationDelivery, NotificationDigest, NotificationEvent, OneTimeCode, ProviderConfiguration)


@admin.register(NotificationDelivery)
class DeliveryAdmin(admin.ModelAdmin):
    list_display = ("id", "channel", "provider", "status", "destination", "attempts", "created_at", "sent_at", "delivered_at")
    list_filter = ("channel", "status", "provider")
    search_fields = ("provider_message_id", "user__email")
    readonly_fields = [f.name for f in NotificationDelivery._meta.fields]


@admin.register(NotificationEvent)
class EventAdmin(admin.ModelAdmin):
    list_display = ("id", "event_type", "user", "key", "created_at")
    list_filter = ("event_type",)
    search_fields = ("key", "user__email")
    readonly_fields = ("key", "event_type", "user", "notification", "created_at")
    exclude = ("payload",)  # may hold a code for a few minutes


@admin.register(MessageLog)
class MessageLogAdmin(admin.ModelAdmin):
    list_display = ("id", "channel", "provider", "direction", "ok", "status", "http_status", "created_at")
    list_filter = ("channel", "direction", "ok")
    readonly_fields = [f.name for f in MessageLog._meta.fields]


@admin.register(MessageTemplate)
class TemplateAdmin(admin.ModelAdmin):
    list_display = ("event", "channel", "language", "is_active", "updated_at")
    list_filter = ("channel", "is_active")


@admin.register(ProviderConfiguration)
class ProviderAdmin(admin.ModelAdmin):
    list_display = ("channel", "provider", "is_enabled", "sender_id", "updated_at")


@admin.register(CommunicationConsent)
class ConsentAdmin(admin.ModelAdmin):
    list_display = ("user", "channel", "purpose", "granted", "source", "created_at")
    list_filter = ("channel", "purpose", "granted", "source")
    search_fields = ("user__email",)

    def has_change_permission(self, request, obj=None):
        return False  # history is never edited

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(CommunicationPreference, list_display=("user", "category", "channel", "enabled"))
admin.site.register(DeviceToken, list_display=("user", "platform", "is_active", "last_seen_at"))
admin.site.register(NotificationDigest, list_display=("user", "kind", "frequency", "item_count", "created_at"))


@admin.register(OneTimeCode)
class CodeAdmin(admin.ModelAdmin):
    list_display = ("user", "purpose", "channel", "expires_at", "attempts", "used_at")
    exclude = ("code_hash", "destination_hash")
