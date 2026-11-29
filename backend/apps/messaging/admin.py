from django.contrib import admin

from .models import Conversation, Message, MessageAttachment, Participant


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    readonly_fields = ("sender", "body", "created_at")
    can_delete = False


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "subject", "buyer", "seller", "business", "last_message_at")
    search_fields = ("subject", "buyer__email", "seller__email", "listing__public_reference")
    raw_id_fields = ("listing", "business", "buyer", "seller")
    inlines = [MessageInline]


@admin.register(MessageAttachment)
class MessageAttachmentAdmin(admin.ModelAdmin):
    list_display = ("message", "created_at")
    raw_id_fields = ("message",)
