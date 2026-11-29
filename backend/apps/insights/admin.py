from django.contrib import admin

from .models import AdvertisingEnquiry, BannerDailyStat, ListingDailyStat


@admin.register(AdvertisingEnquiry)
class AdvertisingEnquiryAdmin(admin.ModelAdmin):
    list_display = ("company", "contact_name", "phone", "placement", "months", "status", "invoice_number", "created_at")
    list_filter = ("status", "placement")
    search_fields = ("company", "contact_name", "phone", "email")
    list_editable = ("status",)


@admin.register(ListingDailyStat)
class ListingDailyStatAdmin(admin.ModelAdmin):
    list_display = ("listing", "day", "impressions", "views", "contact_reveals", "whatsapp_clicks", "call_clicks", "inquiries")
    list_filter = ("day",)
    raw_id_fields = ("listing",)


@admin.register(BannerDailyStat)
class BannerDailyStatAdmin(admin.ModelAdmin):
    list_display = ("banner", "day", "impressions", "clicks")
    list_filter = ("day",)
