from django.contrib import admin

from .models import Inquiry, InquiryMessage


class InquiryMessageInline(admin.TabularInline):
    model = InquiryMessage
    extra = 0
    readonly_fields = ("sender", "body", "created_at")


@admin.register(Inquiry)
class InquiryAdmin(admin.ModelAdmin):
    list_display = ("id", "listing", "buyer", "buyer_name", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("listing__public_reference", "listing__title", "buyer__email", "buyer_name", "buyer_phone")
    raw_id_fields = ("listing", "buyer")
    inlines = [InquiryMessageInline]
